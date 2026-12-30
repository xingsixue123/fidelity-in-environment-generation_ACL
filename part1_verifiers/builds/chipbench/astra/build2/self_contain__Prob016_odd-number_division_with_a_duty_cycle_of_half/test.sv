`timescale 1ns/1ps
module tb;
reg clk_in = 0;
reg rst = 0;
wire clk_out7_ref;
wire clk_out7_dut;
RefModule oracle(
    .clk_in(clk_in),
    .rst(rst),
    .clk_out7(clk_out7_ref)
);
TopModule dut(
    .clk_in(clk_in),
    .rst(rst),
    .clk_out7(clk_out7_dut)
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
 if (clk_out7_dut !== clk_out7_ref) begin bad=1; if(errors<8) $display("clk_out7: expected %h got %h at %0t", clk_out7_ref,clk_out7_dut,$time); end
 if(bad) errors=errors+1;
 end end
endtask

task tick; begin
 #2; check(); #3; clk_in=1; #1; check(); #4; clk_in=0; #1; check();
end endtask
task reset_again; begin
 // Entire reset pulse is between clock edges: catches a synchronous-only state reset.
 rst=0; #1; check(); rst=1; #1; check(); tick(); tick();
end endtask


initial begin

rst=1; #2; rst=0; #1; checking=1; check(); tick(); tick(); checking=1; check(); rst=1; #1; check();
repeat(203)tick();reset_again();repeat(150)tick();
completed=1; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) $display("TIMEOUT: test did not complete");
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule
