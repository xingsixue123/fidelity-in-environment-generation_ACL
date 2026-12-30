`timescale 1ns/1ps
module tb;
reg clk = 0;
reg rst = 0;
reg [5:0] stall = 0;
reg flush = 0;
reg [31:0] new_pc = 0;
reg branch_flag_i = 0;
reg [31:0] branch_target_address_i = 0;
wire [31:0] pc_ref;
wire [31:0] pc_dut;
wire ce_ref;
wire ce_dut;
RefModule oracle(
    .clk(clk),
    .rst(rst),
    .stall(stall),
    .flush(flush),
    .new_pc(new_pc),
    .branch_flag_i(branch_flag_i),
    .branch_target_address_i(branch_target_address_i),
    .pc(pc_ref),
    .ce(ce_ref)
);
TopModule dut(
    .clk(clk),
    .rst(rst),
    .stall(stall),
    .flush(flush),
    .new_pc(new_pc),
    .branch_flag_i(branch_flag_i),
    .branch_target_address_i(branch_target_address_i),
    .pc(pc_dut),
    .ce(ce_dut)
);

integer errors=0, samples=0;
bit checking=0, completed=0;
integer i,j,k,t;
reg [31:0] rng=32'h72a40d19;
function [31:0] rnd;
 begin rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5); rnd=rng; end
endfunction
function [31:0] edgeval(input integer x);
 begin case(x%10)
 0:edgeval=0;1:edgeval=1;2:edgeval=32'hffffffff;3:edgeval=32'h80000000;
 4:edgeval=32'h7fffffff;5:edgeval=32'haaaaaaaa;6:edgeval=32'h55555555;
 7:edgeval=31;8:edgeval=32;default:edgeval=32'hffffffe0; endcase end
endfunction
task check;
 reg bad;
 begin if(checking) begin
 bad=0; samples=samples+1;
 if (pc_dut !== pc_ref) begin bad=1; if(errors<8) $display("pc: expected %h got %h at %0t", pc_ref,pc_dut,$time); end
if (ce_dut !== ce_ref) begin bad=1; if(errors<8) $display("ce: expected %h got %h at %0t", ce_ref,ce_dut,$time); end
 if(bad) errors=errors+1;
 end end
endtask

task tick; begin
 #2; check(); #3; clk=1; #1; check(); #4; clk=0; #1; check();
end endtask
task reset_again; begin
 rst=1; tick(); tick(); rst=0; #1; check();
end endtask


initial begin

rst=0; #2; rst=1; #1; tick(); tick(); checking=1; check(); rst=0; #1; check();
for(i=0;i<64;i=i+1) for(j=0;j<4;j=j+1) begin
stall=i; {flush,branch_flag_i}=j; new_pc=rnd(); branch_target_address_i=rnd(); tick(); end
stall=0; flush=1; new_pc=32'hfffffffc; tick(); flush=0; repeat(5) tick();
for(i=0;i<500;i=i+1) begin stall=rnd();flush=(i%7==0);branch_flag_i=rnd();new_pc=rnd();branch_target_address_i=rnd();rst=(i%71<2);tick();end
rst=0;stall=0;flush=0;branch_flag_i=0;repeat(10) tick();
completed=1; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) $display("TIMEOUT: test did not complete");
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule
