`timescale 1ns/1ps
module tb;
reg clk = 0;
reg rst_n = 0;
reg [1:0] wave_choice = 0;
wire [4:0] wave_ref;
wire [4:0] wave_dut;
RefModule oracle(
    .clk(clk),
    .rst_n(rst_n),
    .wave_choice(wave_choice),
    .wave(wave_ref)
);
TopModule dut(
    .clk(clk),
    .rst_n(rst_n),
    .wave_choice(wave_choice),
    .wave(wave_dut)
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
 if (wave_dut !== wave_ref) begin bad=1; if(errors<8) $display("wave: expected %h got %h at %0t", wave_ref,wave_dut,$time); end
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


initial begin

rst_n=1; #2; rst_n=0; #1; checking=1; check(); tick(); tick(); checking=1; check(); rst_n=1; #1; check();
wave_choice=0;repeat(65)tick();wave_choice=1;repeat(67)tick();wave_choice=2;repeat(90)tick();
for(i=0;i<24;i=i+1)begin wave_choice=i%3;repeat(31+i%13)tick();end
reset_again();wave_choice=2;repeat(85)tick();
completed=1; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) $display("TIMEOUT: test did not complete");
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule
