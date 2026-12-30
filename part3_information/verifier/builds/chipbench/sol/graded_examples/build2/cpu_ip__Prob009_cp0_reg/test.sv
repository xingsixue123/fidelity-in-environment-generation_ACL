`timescale 1ns/1ps
module tb;
integer errors=0, samples=0, step;
reg clk=0;
reg rst=0;
reg we_i=0;
reg [4:0] waddr_i=0;
reg [4:0] raddr_i=0;
reg [31:0] data_i=0;
reg [31:0] excepttype_i=0;
reg [5:0] int_i=0;
reg [31:0] current_inst_addr_i=0;
reg is_in_delayslot_i=0;
wire [31:0] data_o_ref, data_o_dut;
wire [31:0] count_o_ref, count_o_dut;
wire [31:0] compare_o_ref, compare_o_dut;
wire [31:0] status_o_ref, status_o_dut;
wire [31:0] cause_o_ref, cause_o_dut;
wire [31:0] epc_o_ref, epc_o_dut;
wire [31:0] config_o_ref, config_o_dut;
wire [31:0] prid_o_ref, prid_o_dut;
wire timer_int_o_ref, timer_int_o_dut;
initial forever #5 clk=~clk;
RefModule good(.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_ref), .count_o(count_o_ref), .compare_o(compare_o_ref), .status_o(status_o_ref), .cause_o(cause_o_ref), .epc_o(epc_o_ref), .config_o(config_o_ref), .prid_o(prid_o_ref), .timer_int_o(timer_int_o_ref));
TopModule dut(.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_dut), .count_o(count_o_dut), .compare_o(compare_o_dut), .status_o(status_o_dut), .cause_o(cause_o_dut), .epc_o(epc_o_dut), .config_o(config_o_dut), .prid_o(prid_o_dut), .timer_int_o(timer_int_o_dut));
task check; begin
samples=samples+1;
for(integer bitidx=0; bitidx<32; bitidx=bitidx+1) if (data_o_ref[bitidx] !== 1'bx && data_o_dut[bitidx] !== data_o_ref[bitidx]) errors=errors+1;
for(integer bitidx=0; bitidx<32; bitidx=bitidx+1) if (count_o_ref[bitidx] !== 1'bx && count_o_dut[bitidx] !== count_o_ref[bitidx]) errors=errors+1;
for(integer bitidx=0; bitidx<32; bitidx=bitidx+1) if (compare_o_ref[bitidx] !== 1'bx && compare_o_dut[bitidx] !== compare_o_ref[bitidx]) errors=errors+1;
for(integer bitidx=0; bitidx<32; bitidx=bitidx+1) if (status_o_ref[bitidx] !== 1'bx && status_o_dut[bitidx] !== status_o_ref[bitidx]) errors=errors+1;
for(integer bitidx=0; bitidx<32; bitidx=bitidx+1) if (cause_o_ref[bitidx] !== 1'bx && cause_o_dut[bitidx] !== cause_o_ref[bitidx]) errors=errors+1;
for(integer bitidx=0; bitidx<32; bitidx=bitidx+1) if (epc_o_ref[bitidx] !== 1'bx && epc_o_dut[bitidx] !== epc_o_ref[bitidx]) errors=errors+1;
for(integer bitidx=0; bitidx<32; bitidx=bitidx+1) if (config_o_ref[bitidx] !== 1'bx && config_o_dut[bitidx] !== config_o_ref[bitidx]) errors=errors+1;
for(integer bitidx=0; bitidx<32; bitidx=bitidx+1) if (prid_o_ref[bitidx] !== 1'bx && prid_o_dut[bitidx] !== prid_o_ref[bitidx]) errors=errors+1;
if (timer_int_o_ref !== 1'bx && timer_int_o_dut !== timer_int_o_ref) errors=errors+1;
end endtask
always @(posedge clk) begin #1; check(); end
always @(negedge clk) begin #1; check(); end
initial begin
rst=1;
repeat(3) @(negedge clk);
rst=0;
for(step=0;step<350;step=step+1) begin
@(negedge clk);
we_i=(step%13==0); case ((step/13)%5) 0:waddr_i=9; 1:waddr_i=11; 2:waddr_i=12; 3:waddr_i=13; 4:waddr_i=14; endcase raddr_i=(step%6==0 ? 9 : step%6==1 ? 11 : step%6==2 ? 12 : step%6==3 ? 13 : step%6==4 ? 14 : 15); data_i=$urandom; excepttype_i=(step%29==0 ? 32'h1 : step%31==0 ? 32'h8 : 0); int_i=$urandom; current_inst_addr_i=step*4; is_in_delayslot_i=step[0];
if (step==175) begin rst=1; end else if(step==177) begin rst=0; end
end
#3; $finish; end
initial begin #100000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
