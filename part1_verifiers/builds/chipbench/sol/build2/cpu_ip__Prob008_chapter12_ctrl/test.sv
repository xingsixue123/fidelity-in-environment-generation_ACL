`timescale 1ns/1ps
module tb;
reg rst=1;
reg [31:0] excepttype_i=0;
reg [31:0] cp0_epc_i=0;
reg stallreq_from_if=0;
reg stallreq_from_id=0;
reg stallreq_from_ex=0;
reg stallreq_from_mem=0;
wire [31:0] new_pc_r,new_pc_c;
wire flush_r,flush_c;
wire [5:0] stall_r,stall_c;
integer errors=0,samples=0;
RefModule r(.rst(rst),.excepttype_i(excepttype_i),.cp0_epc_i(cp0_epc_i),.stallreq_from_if(stallreq_from_if),.stallreq_from_id(stallreq_from_id),.stallreq_from_ex(stallreq_from_ex),.stallreq_from_mem(stallreq_from_mem),.new_pc(new_pc_r),.flush(flush_r),.stall(stall_r));
TopModule dut(.rst(rst),.excepttype_i(excepttype_i),.cp0_epc_i(cp0_epc_i),.stallreq_from_if(stallreq_from_if),.stallreq_from_id(stallreq_from_id),.stallreq_from_ex(stallreq_from_ex),.stallreq_from_mem(stallreq_from_mem),.new_pc(new_pc_c),.flush(flush_c),.stall(stall_c));
task check;begin samples=samples+1;if((new_pc_r !== new_pc_c) || (flush_r !== flush_c) || (stall_r !== stall_c)) errors=errors+1;end endtask
reg testing=0;integer i;
initial begin
#2;
rst=0;
testing=1;
for(i=0;i<300;i=i+1) begin
#3;
excepttype_i=$urandom;
cp0_epc_i=$urandom;
stallreq_from_if=$urandom;
stallreq_from_id=$urandom;
stallreq_from_ex=$urandom;
stallreq_from_mem=$urandom;
if(i==150) begin rst=1;#1;check();rst=0;end
excepttype_i=i%8==0?0:i%8==1?1:i%8==2?8:i%8==3?10:i%8==4?12:i%8==5?13:14;
#1;check();
end
#2;
$finish;end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
