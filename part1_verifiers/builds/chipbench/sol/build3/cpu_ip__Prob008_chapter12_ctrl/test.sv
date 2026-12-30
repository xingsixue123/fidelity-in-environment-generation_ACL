`timescale 1ns/1ps
module tb;
integer errors=0,samples=0;
reg rst=0;
reg [31:0] excepttype_i=0;
reg [31:0] cp0_epc_i=0;
reg stallreq_from_if=0;
reg stallreq_from_id=0;
reg stallreq_from_ex=0;
reg stallreq_from_mem=0;
wire [31:0] new_pc_r,new_pc_d;
wire flush_r,flush_d;
wire [5:0] stall_r,stall_d;
RefModule ref_inst(.rst(rst),.excepttype_i(excepttype_i),.cp0_epc_i(cp0_epc_i),.stallreq_from_if(stallreq_from_if),.stallreq_from_id(stallreq_from_id),.stallreq_from_ex(stallreq_from_ex),.stallreq_from_mem(stallreq_from_mem),.new_pc(new_pc_r),.flush(flush_r),.stall(stall_r));
TopModule dut_inst(.rst(rst),.excepttype_i(excepttype_i),.cp0_epc_i(cp0_epc_i),.stallreq_from_if(stallreq_from_if),.stallreq_from_id(stallreq_from_id),.stallreq_from_ex(stallreq_from_ex),.stallreq_from_mem(stallreq_from_mem),.new_pc(new_pc_d),.flush(flush_d),.stall(stall_d));
task check; begin samples=samples+1; if((new_pc_r !== new_pc_d) || (flush_r !== flush_d) || (stall_r !== stall_d)) begin errors=errors+1; if(errors<8) $display("Mismatch %s at %0t", "cpu_ip__Prob008_chapter12_ctrl",$time);end end endtask
initial rst=1;
integer k; initial begin
#2; check; #18;
rst=0;
excepttype_i=0;
cp0_epc_i=0;
stallreq_from_if=0;
stallreq_from_id=0;
stallreq_from_ex=0;
stallreq_from_mem=0;
for(k=0;k<500;k=k+1) begin #5;
excepttype_i=(k%12==0?1:k%12==1?8:k%12==2?10:k%12==3?12:k%12==4?13:k%12==5?14:0);
cp0_epc_i=$random;
stallreq_from_if=$random;
stallreq_from_id=$random;
stallreq_from_ex=$random;
stallreq_from_mem=$random;
if(k%137==136) rst=1; else rst=0;
#2; check;
end $finish; end
initial begin #1000000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
