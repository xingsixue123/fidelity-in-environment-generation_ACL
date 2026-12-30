`timescale 1ns/1ps
module tb;
reg rst; reg [31:0] excepttype_i,cp0_epc_i; reg stallreq_from_if,stallreq_from_id,stallreq_from_ex,stallreq_from_mem;
wire [31:0] new_pc_ref,new_pc_dut;
wire flush_ref,flush_dut;
wire [5:0] stall_ref,stall_dut;
reg clk=0; always #5 clk=~clk;
integer errors=0,samples=0,i;
RefModule ref_i(.rst(rst),.excepttype_i(excepttype_i),.cp0_epc_i(cp0_epc_i),.stallreq_from_if(stallreq_from_if),.stallreq_from_id(stallreq_from_id),.stallreq_from_ex(stallreq_from_ex),.stallreq_from_mem(stallreq_from_mem),.new_pc(new_pc_ref),.flush(flush_ref),.stall(stall_ref));
TopModule dut(.rst(rst),.excepttype_i(excepttype_i),.cp0_epc_i(cp0_epc_i),.stallreq_from_if(stallreq_from_if),.stallreq_from_id(stallreq_from_id),.stallreq_from_ex(stallreq_from_ex),.stallreq_from_mem(stallreq_from_mem),.new_pc(new_pc_dut),.flush(flush_dut),.stall(stall_dut));
task sample;begin #1;samples=samples+1;if({new_pc_ref,flush_ref,stall_ref} !== {new_pc_dut,flush_dut,stall_dut}) errors=errors+1;end endtask
initial begin
  for(i=0;i<1000;i=i+1) begin rst=$urandom%8==0; excepttype_i=(i%17==0)?32'h1:(i%17==1)?32'h8:(i%17==2)?32'ha:(i%17==3)?32'hc:(i%17==4)?32'hd:(i%17==5)?32'he:0; cp0_epc_i=$urandom; {stallreq_from_if,stallreq_from_id,stallreq_from_ex,stallreq_from_mem}=$urandom; sample; end
  $finish;
end
initial begin #200000 $display("TIMEOUT");$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
