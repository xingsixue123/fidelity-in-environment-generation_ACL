`timescale 1ns/1ps
module tb;
reg clk = 0;
reg rst_n = 0;
reg data = 0;
reg data_valid = 0;
wire match_ref;
wire match_dut;
RefModule oracle(
    .clk(clk),
    .rst_n(rst_n),
    .data(data),
    .data_valid(data_valid),
    .match(match_ref)
);
TopModule dut(
    .clk(clk),
    .rst_n(rst_n),
    .data(data),
    .data_valid(data_valid),
    .match(match_dut)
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
 if (match_dut !== match_ref) begin bad=1; if(errors<8) $display("match: expected %h got %h at %0t", match_ref,match_dut,$time); end
 if(bad) errors=errors+1;
 end end
endtask

task tick; begin
 #2; check(); #3; clk=1; #1; check(); #4; clk=0; #1; check();
end endtask
task reset_again; begin
 // Entire reset pulse is between clock edges: catches a synchronous-only state reset.
 rst_n=0; #1; check(); rst_n=1; #1; check(); tick(); tick();
end endtask

task bits(input [63:0] value,input integer n); integer b; begin
for(b=n-1;b>=0;b=b-1) begin data=value[b];tick();end end endtask
initial begin

rst_n=1; #2; rst_n=0; #1; checking=1; check(); tick(); tick(); checking=1; check(); rst_n=1; #1; check();
data_valid=1;bits(3,3);data_valid=0;reset_again();data_valid=1;bits(0,1);
bits(64'h6666666666666666,64);bits(64'h6db6db6db6db6db6d,64);
for(i=0;i<256;i=i+1)begin data_valid=1;bits(i,8);data_valid=0;repeat(3)tick();end
for(i=0;i<2000;i=i+1)begin data=rnd();data_valid=(rnd()%4!=0);tick();if(i%431==0)reset_again();end
completed=1; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) $display("TIMEOUT: test did not complete");
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule
