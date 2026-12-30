`timescale 1ns/1ps
module tb;
reg clk = 0;
reg rst = 0;
reg data = 0;
wire flag_ref;
wire flag_dut;
RefModule oracle(
    .clk(clk),
    .rst(rst),
    .data(data),
    .flag(flag_ref)
);
TopModule dut(
    .clk(clk),
    .rst(rst),
    .data(data),
    .flag(flag_dut)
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
 if (flag_dut !== flag_ref) begin bad=1; if(errors<8) $display("flag: expected %h got %h at %0t", flag_ref,flag_dut,$time); end
 if(bad) errors=errors+1;
 end end
endtask

task tick; begin
 #2; check(); #3; clk=1; #1; check(); #4; clk=0; #1; check();
end endtask
task reset_again; begin
 // Entire reset pulse is between clock edges: catches a synchronous-only state reset.
 rst=0; #1; check(); rst=1; #1; check(); tick(); tick();
end endtask

task bits(input [63:0] value,input integer n); integer b; begin
for(b=n-1;b>=0;b=b-1) begin data=value[b];tick();end end endtask
initial begin

rst=1; #2; rst=0; #1; checking=1; check(); tick(); tick(); checking=1; check(); rst=1; #1; check();
bits(64'hb6db6db6db6db6db,64);bits(64'hffffffff00000000,64);
for(i=0;i<256;i=i+1)bits(i,8);
for(i=0;i<1200;i=i+1)begin data=rnd();tick();if(i%301==0)reset_again();end
completed=1; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) $display("TIMEOUT: test did not complete");
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule
