`timescale 1ns/1ps
module tb;
integer errors=0, samples=0;
reg clk;
reg rst;
reg we_i;
reg [4:0] waddr_i;
reg [4:0] raddr_i;
reg [31:0] data_i;
reg [31:0] excepttype_i;
reg [5:0] int_i;
reg [31:0] current_inst_addr_i;
reg is_in_delayslot_i;
wire [31:0] data_o_ref, data_o_dut;
wire [31:0] count_o_ref, count_o_dut;
wire [31:0] compare_o_ref, compare_o_dut;
wire [31:0] status_o_ref, status_o_dut;
wire [31:0] cause_o_ref, cause_o_dut;
wire [31:0] epc_o_ref, epc_o_dut;
wire [31:0] config_o_ref, config_o_dut;
wire [31:0] prid_o_ref, prid_o_dut;
wire timer_int_o_ref, timer_int_o_dut;
initial clk=0;
always #5 clk=~clk;
RefModule u_ref (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_ref), .count_o(count_o_ref), .compare_o(compare_o_ref), .status_o(status_o_ref), .cause_o(cause_o_ref), .epc_o(epc_o_ref), .config_o(config_o_ref), .prid_o(prid_o_ref), .timer_int_o(timer_int_o_ref));
TopModule u_dut (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_dut), .count_o(count_o_dut), .compare_o(compare_o_dut), .status_o(status_o_dut), .cause_o(cause_o_dut), .epc_o(epc_o_dut), .config_o(config_o_dut), .prid_o(prid_o_dut), .timer_int_o(timer_int_o_dut));
task check; begin
samples=samples+1;
if ((data_o_dut !== data_o_ref) || (count_o_dut !== count_o_ref) || (compare_o_dut !== compare_o_ref) || (status_o_dut !== status_o_ref) || (cause_o_dut !== cause_o_ref) || (epc_o_dut !== epc_o_ref) || (config_o_dut !== config_o_ref) || (prid_o_dut !== prid_o_ref) || (timer_int_o_dut !== timer_int_o_ref)) begin
errors=errors+1;
if (errors<=8) $display("mismatch at %0t sample %0d",$time,samples);
end
end endtask
final $display("Mismatches: %0d in %0d samples",errors,samples);
initial begin #5000000; $display("TIMEOUT"); $finish; end
integer i;
initial begin
rst = 1'b0;
we_i=0;
waddr_i=0;
raddr_i=0;
data_i=0;
excepttype_i=0;
int_i=0;
current_inst_addr_i=0;
is_in_delayslot_i=0;
#2;
rst = 1'b1;
repeat (4) @(negedge clk);
#1; check();
rst = 1'b0;
for(i=0;i<260;i=i+1) begin
@(negedge clk);
we_i=(i%13==0 || i%17==0 || ($urandom%4==0));
waddr_i=(i/3)%17;
raddr_i=(i/3)%17;
data_i=$urandom;
excepttype_i=(i%13==0)?32'h1:(i%13==1)?32'h8:(i%13==2)?32'ha:(i%13==3)?32'hc:(i%13==4)?32'hd:(i%13==5)?32'he:0;
int_i=$urandom;
current_inst_addr_i=$urandom;
is_in_delayslot_i=(i%13==0 || i%17==0 || ($urandom%4==0));
#1; check();
@(posedge clk);
#2; check();
if (i==130) begin
rst = 1'b1;
#1; check();
@(posedge clk); #2; check();
rst = 1'b0;
end
end
#10; $finish;
end
endmodule
