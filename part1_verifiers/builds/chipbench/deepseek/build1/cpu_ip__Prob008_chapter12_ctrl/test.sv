`timescale 1ns/1ps
module tb;
    reg rst; reg [31:0] excepttype_i, cp0_epc_i;
    reg stallreq_from_if,stallreq_from_id,stallreq_from_ex,stallreq_from_mem;
    wire [31:0] new_pc_r,new_pc_d;
    wire flush_r,flush_d;
    wire [5:0] stall_r,stall_d;
    wire [40:0] all_r={new_pc_r,flush_r,stall_r};
    wire [40:0] all_d={new_pc_d,flush_d,stall_d};
    RefModule r(.rst(rst),.excepttype_i(excepttype_i),.cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if),.stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex),.stallreq_from_mem(stallreq_from_mem),
        .new_pc(new_pc_r),.flush(flush_r),.stall(stall_r));
    TopModule d(.rst(rst),.excepttype_i(excepttype_i),.cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if),.stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex),.stallreq_from_mem(stallreq_from_mem),
        .new_pc(new_pc_d),.flush(flush_d),.stall(stall_d));
    integer errors=0,samples=0,i;
    task check; begin
        samples=samples+1;
        if (all_r!==all_d) begin
            errors=errors+1;
            if(errors<=10) $display("MISMATCH t=%0t rst=%b exc=%h ref=%b dut=%b",$time,rst,excepttype_i,all_r,all_d);
        end
    end endtask
    initial begin
        rst=0;excepttype_i=0;cp0_epc_i=0;
        stallreq_from_if=0;stallreq_from_id=0;stallreq_from_ex=0;stallreq_from_mem=0;
        // all stall combinations
        for(i=0;i<16;i=i+1) begin
            {stallreq_from_mem,stallreq_from_ex,stallreq_from_id,stallreq_from_if}=i[3:0];
            excepttype_i=0;rst=0;#1;check;
        end
        // exception types
        rst=0;
        excepttype_i=32'h1; cp0_epc_i=32'h12345678; #1;check;
        excepttype_i=32'h8; #1;check;
        excepttype_i=32'ha; #1;check;
        excepttype_i=32'hc; #1;check;
        excepttype_i=32'hd; #1;check;
        excepttype_i=32'he; #1;check;
        excepttype_i=32'h1234; cp0_epc_i=0; #1;check;
        // exceptions take priority over stall
        excepttype_i=32'h8; stallreq_from_mem=1;stallreq_from_ex=1;stallreq_from_id=1;stallreq_from_if=1; #1;check;
        // reset priority
        rst=1; excepttype_i=32'h1; #1;check;
        for(i=0;i<500;i=i+1) begin
            rst=($urandom%10==0);
            excepttype_i=({$urandom,$urandom}) % 6;
            case(excepttype_i) 0:; 1:; 2:; 3:; 4:; 5:; endcase
            cp0_epc_i=$urandom;
            stallreq_from_if=$urandom;stallreq_from_id=$urandom;stallreq_from_ex=$urandom;stallreq_from_mem=$urandom;
            #1;check;
        end
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
