`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst; reg [31:0] et,epc; reg ifr,idr,exr,memr;
    wire [31:0] np_r,np_d; wire fl_r,fl_d; wire [5:0] st_r,st_d;
    integer errors=0,samples=0,i; reg [31:0] ets [0:6]; integer k; reg dc;
    RefModule r(.rst(rst),.excepttype_i(et),.cp0_epc_i(epc),.stallreq_from_if(ifr),.stallreq_from_id(idr),.stallreq_from_ex(exr),.stallreq_from_mem(memr),.new_pc(np_r),.flush(fl_r),.stall(st_r));
    TopModule d(.rst(rst),.excepttype_i(et),.cp0_epc_i(epc),.stallreq_from_if(ifr),.stallreq_from_id(idr),.stallreq_from_ex(exr),.stallreq_from_mem(memr),.new_pc(np_d),.flush(fl_d),.stall(st_d));
    task chk; begin
        samples=samples+1;
        dc = (!rst) && (et==0) && (ifr||idr||exr||memr);
        if(!dc && (np_r !== (np_r ^ np_d ^ np_r))) begin if(errors==0) $display("new_pc mismatch at %0t ref=%h dut=%h",$time,np_r,np_d); errors=errors+1; end
        if(fl_r !== fl_d) begin if(errors==0) $display("flush mismatch at %0t",$time); errors=errors+1; end
        if(st_r !== st_d) begin if(errors==0) $display("stall mismatch at %0t ref=%b dut=%b",$time,st_r,st_d); errors=errors+1; end
    end endtask
    initial begin
        ets[0]=32'h1; ets[1]=32'h8; ets[2]=32'hA; ets[3]=32'hD; ets[4]=32'hC; ets[5]=32'hE; ets[6]=0;
        rst=1; et=0; epc=0; ifr=0;idr=0;exr=0;memr=0; #1; chk; @(negedge clk);
        rst=0; #1; chk; @(negedge clk);
        for(k=0;k<7;k=k+1) for(i=0;i<16;i=i+1) begin
            et=ets[k]; epc=$urandom; memr=i[0]; exr=i[1]; idr=i[2]; ifr=i[3]; rst=(i==5);
            #1; chk; @(negedge clk);
        end
        for(i=0;i<500;i=i+1) begin
            rst=($urandom&31)==0; et=ets[$urandom_range(0,6)]; epc=$urandom;
            memr=$urandom&1; exr=$urandom&1; idr=$urandom&1; ifr=$urandom&1;
            #1; chk; @(negedge clk);
        end
        $finish;
    end
    initial begin #100000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
