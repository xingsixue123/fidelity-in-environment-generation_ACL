`timescale 1ns/1ps
module tb;
integer errors=0, samples=0, step;
reg clk=0;
reg rst=0;
reg [5:0] stall=0;
reg flush=0;
reg [31:0] new_pc=0;
reg branch_flag_i=0;
reg [31:0] branch_target_address_i=0;
wire [31:0] pc_ref, pc_dut;
wire ce_ref, ce_dut;
initial forever #5 clk=~clk;
RefModule good(.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_ref), .ce(ce_ref));
TopModule dut(.clk(clk), .rst(rst), .stall(stall), .flush(flush), .new_pc(new_pc), .branch_flag_i(branch_flag_i), .branch_target_address_i(branch_target_address_i), .pc(pc_dut), .ce(ce_dut));
task check; begin
samples=samples+1;
for(integer bitidx=0; bitidx<32; bitidx=bitidx+1) if (pc_ref[bitidx] !== 1'bx && pc_dut[bitidx] !== pc_ref[bitidx]) errors=errors+1;
if (ce_ref !== 1'bx && ce_dut !== ce_ref) errors=errors+1;
end endtask
always @(posedge clk) begin #1; check(); end
always @(negedge clk) begin #1; check(); end
initial begin
rst=1;
repeat(3) @(negedge clk);
rst=0;
for(step=0;step<250;step=step+1) begin
@(negedge clk);
stall=(step%13==0 ? 6'b000001 : 0); flush=(step%29==0); new_pc=step*16; branch_flag_i=(step%17==0); branch_target_address_i=step*32;
if (step==125) begin rst=1; end else if(step==127) begin rst=0; end
end
#3; $finish; end
initial begin #100000; $display("TIMEOUT"); $finish; end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
