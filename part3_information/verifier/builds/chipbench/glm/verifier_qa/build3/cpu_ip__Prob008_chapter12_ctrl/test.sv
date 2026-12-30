`timescale 1ps/1ps
module tb;
logic rst=0; logic [31:0] excepttype_i=0,cp0_epc_i=0;
logic stallreq_from_if=0,stallreq_from_id=0,stallreq_from_ex=0,stallreq_from_mem=0;
logic [31:0] ref_new_pc,dut_new_pc; logic ref_flush,dut_flush; logic [5:0] ref_stall,dut_stall;
int errors,samples;
task compare; if({ref_new_pc,ref_flush,ref_stall}!=={dut_new_pc,dut_flush,dut_stall}) begin if(!errors) $display("First mismatch except=%h",excepttype_i); errors++; end samples++; endtask
initial begin
 rst=1; #1 compare; rst=0;
 repeat(5000) begin
  excepttype_i=$urandom_range(0,14); cp0_epc_i=$urandom;
  {stallreq_from_if,stallreq_from_id,stallreq_from_ex,stallreq_from_mem}=$urandom;
  #1 compare;
 end
 $display("Mismatches: %0d in %0d samples",errors,samples); $finish;
end
RefModule ref_i(.rst,.excepttype_i,.cp0_epc_i,.stallreq_from_if,.stallreq_from_id,.stallreq_from_ex,.stallreq_from_mem,.new_pc(ref_new_pc),.flush(ref_flush),.stall(ref_stall));
TopModule dut_i(.rst,.excepttype_i,.cp0_epc_i,.stallreq_from_if,.stallreq_from_id,.stallreq_from_ex,.stallreq_from_mem,.new_pc(dut_new_pc),.flush(dut_flush),.stall(dut_stall));
endmodule
