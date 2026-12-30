`timescale 1ns/1ps
module tb;
integer errors=0, samples=0;
reg clk;
reg rst;
reg signed_div_i;
reg [31:0] opdata1_i;
reg [31:0] opdata2_i;
reg start_i;
reg annul_i;
wire [63:0] result_o_ref, result_o_dut;
wire ready_o_ref, ready_o_dut;
initial clk=0;
always #5 clk=~clk;
RefModule u_ref (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_ref), .ready_o(ready_o_ref));
TopModule u_dut (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i), .result_o(result_o_dut), .ready_o(ready_o_dut));
task check; begin
samples=samples+1;
if ((result_o_dut !== result_o_ref) || (ready_o_dut !== ready_o_ref)) begin
errors=errors+1;
if (errors<=8) $display("mismatch at %0t sample %0d",$time,samples);
end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #5000000; $display("TIMEOUT"); $finish; end
integer i;
initial begin
rst = 1'b0;
signed_div_i=0;
opdata1_i=0;
opdata2_i=0;
start_i=0;
annul_i=0;
#2;
rst = 1'b1;
repeat (4) @(negedge clk);
#1; check();
rst = 1'b0;
for(i=0;i<600;i=i+1) begin
@(negedge clk);
signed_div_i=((i/50)%2==0);
opdata1_i=(i/50)%4==0 ? 32'h80000001 : ((i/50)%4==1 ? 32'h12345678 : ((i/50)%4==2 ? 32'h0000000d : 32'h00001001));
opdata2_i=(i/50)%4==0 ? 32'h00000000 : ((i/50)%4==1 ? 32'h00000003 : ((i/50)%4==2 ? 32'hfffffffb : 32'h00000001));
start_i=(i%50 < 40) && !(i>=320 && i<350);
annul_i=(i==320);
#1; check();
@(posedge clk);
#2; check();

end
#10; $finish;
end
endmodule
