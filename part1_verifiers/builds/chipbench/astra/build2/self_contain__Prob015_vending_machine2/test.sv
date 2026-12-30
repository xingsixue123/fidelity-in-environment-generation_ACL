`timescale 1ns/1ps
module tb;
reg clk = 0;
reg rst = 0;
reg d1 = 0;
reg d2 = 0;
reg sel = 0;
wire out1_ref;
wire out1_dut;
wire out2_ref;
wire out2_dut;
wire out3_ref;
wire out3_dut;
RefModule oracle(
    .clk(clk),
    .rst(rst),
    .d1(d1),
    .d2(d2),
    .sel(sel),
    .out1(out1_ref),
    .out2(out2_ref),
    .out3(out3_ref)
);
TopModule dut(
    .clk(clk),
    .rst(rst),
    .d1(d1),
    .d2(d2),
    .sel(sel),
    .out1(out1_dut),
    .out2(out2_dut),
    .out3(out3_dut)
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
 if (out1_dut !== out1_ref) begin bad=1; if(errors<8) $display("out1: expected %h got %h at %0t", out1_ref,out1_dut,$time); end
if (out2_dut !== out2_ref) begin bad=1; if(errors<8) $display("out2: expected %h got %h at %0t", out2_ref,out2_dut,$time); end
if (out3_dut !== out3_ref) begin bad=1; if(errors<8) $display("out3: expected %h got %h at %0t", out3_ref,out3_dut,$time); end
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


initial begin

rst=1; #2; rst=0; #1; checking=1; check(); tick(); tick(); checking=1; check(); rst=1; #1; check();
for(i=0;i<2;i=i+1)begin sel=i;d1=1;d2=0;repeat(30)tick();d1=0;d2=1;repeat(30)tick();d1=1;repeat(30)tick();end
for(i=0;i<1500;i=i+1)begin d1=rnd();d2=rnd();sel=rnd();tick();if(i%311==0)reset_again();end
completed=1; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) $display("TIMEOUT: test did not complete");
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule
