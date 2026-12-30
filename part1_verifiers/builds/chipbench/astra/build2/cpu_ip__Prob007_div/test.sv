`timescale 1ns/1ps
module tb;
reg clk = 0;
reg rst = 0;
reg signed_div_i = 0;
reg [31:0] opdata1_i = 0;
reg [31:0] opdata2_i = 0;
reg start_i = 0;
reg annul_i = 0;
wire [63:0] result_o_ref;
wire [63:0] result_o_dut;
wire ready_o_ref;
wire ready_o_dut;
RefModule oracle(
    .clk(clk),
    .rst(rst),
    .signed_div_i(signed_div_i),
    .opdata1_i(opdata1_i),
    .opdata2_i(opdata2_i),
    .start_i(start_i),
    .annul_i(annul_i),
    .result_o(result_o_ref),
    .ready_o(ready_o_ref)
);
TopModule dut(
    .clk(clk),
    .rst(rst),
    .signed_div_i(signed_div_i),
    .opdata1_i(opdata1_i),
    .opdata2_i(opdata2_i),
    .start_i(start_i),
    .annul_i(annul_i),
    .result_o(result_o_dut),
    .ready_o(ready_o_dut)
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
 if (result_o_dut !== result_o_ref) begin bad=1; if(errors<8) $display("result_o: expected %h got %h at %0t", result_o_ref,result_o_dut,$time); end
if (ready_o_dut !== ready_o_ref) begin bad=1; if(errors<8) $display("ready_o: expected %h got %h at %0t", ready_o_ref,ready_o_dut,$time); end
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
for(i=0;i<10;i=i+1)for(j=0;j<10;j=j+1)begin
signed_div_i=i%2;opdata1_i=edgeval(i);opdata2_i=edgeval(j);start_i=1;tick();repeat(36)tick();repeat(3)tick();start_i=0;tick();end
for(i=0;i<100;i=i+1)begin
signed_div_i=rnd();opdata1_i=rnd();opdata2_i=rnd();start_i=1;tick();
for(j=1;j<=34;j=j+1)begin
if(i%4==0 && j==33)begin signed_div_i=rnd();opdata1_i=rnd();opdata2_i=rnd();end
if(i%4==0 && j==34)begin signed_div_i=rnd();opdata1_i=rnd();opdata2_i=rnd();end
tick();end
repeat(2)tick();start_i=0;tick();end
// Cancellation, discarded completion, and reset while occupied.
for(i=1;i<34;i=i+5)begin opdata1_i=32'hfedcba98;opdata2_i=37;signed_div_i=0;start_i=1;tick();repeat(i)tick();annul_i=1;tick();annul_i=0;start_i=0;repeat(38)tick();end
start_i=1;opdata2_i=7;tick();repeat(33)tick();start_i=0;tick();repeat(3)tick();
start_i=1;tick();repeat(7)tick();rst=1;tick();start_i=0;rst=0;repeat(40)tick();
completed=1; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) $display("TIMEOUT: test did not complete");
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule
