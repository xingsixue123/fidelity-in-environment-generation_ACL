`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst; reg [31:0] excepttype_i,cp0_epc_i; reg sif,sid,sex,smem;
    wire [31:0] p1,p2; wire f1,f2; wire [5:0] st1,st2; integer errors=0,samples=0,i;
    RefModule r(.rst(rst),.excepttype_i(excepttype_i),.cp0_epc_i(cp0_epc_i),.stallreq_from_if(sif),.stallreq_from_id(sid),.stallreq_from_ex(sex),.stallreq_from_mem(smem),.new_pc(p1),.flush(f1),.stall(st1));
    TopModule d(.rst(rst),.excepttype_i(excepttype_i),.cp0_epc_i(cp0_epc_i),.stallreq_from_if(sif),.stallreq_from_id(sid),.stallreq_from_ex(sex),.stallreq_from_mem(smem),.new_pc(p2),.flush(f2),.stall(st2));
    always @(posedge clk) begin #1; samples=samples+1; if({p1,f1,st1}!=={p2,f2,st2}) begin errors=errors+1; if(errors<5) $display("bad t=%0t ex=%h ref=%h/%b/%b dut=%h/%b/%b",$time,excepttype_i,p1,f1,st1,p2,f2,st2); end end
    initial begin
        rst=1; excepttype_i=0; cp0_epc_i=0; sif=0;sid=0;sex=0;smem=0;
        for(i=0;i<8;i=i+1) begin @(negedge clk); rst=(i<2); end
        for(i=0;i<200;i=i+1) begin @(negedge clk); rst=0; cp0_epc_i=$urandom; excepttype_i=($urandom%6==0)?(32'h00000001<<($urandom%5)):($urandom%5==0?32'h0000000e:32'h00000002); sif=$urandom;sid=$urandom;sex=$urandom;smem=$urandom; end
        @(negedge clk); rst=1; repeat(3) @(negedge clk); $finish;
    end
    initial begin #30000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
