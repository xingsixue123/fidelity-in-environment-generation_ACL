`timescale 1ns/1ps
module tb;
reg clk = 0;
reg rst_n = 0;
reg pass_request = 0;
wire [7:0] clock_ref;
wire [7:0] clock_dut;
wire red_ref;
wire red_dut;
wire yellow_ref;
wire yellow_dut;
wire green_ref;
wire green_dut;
RefModule oracle(
    .clk(clk),
    .rst_n(rst_n),
    .pass_request(pass_request),
    .clock(clock_ref),
    .red(red_ref),
    .yellow(yellow_ref),
    .green(green_ref)
);
TopModule dut(
    .clk(clk),
    .rst_n(rst_n),
    .pass_request(pass_request),
    .clock(clock_dut),
    .red(red_dut),
    .yellow(yellow_dut),
    .green(green_dut)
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
 if (clock_dut !== clock_ref) begin bad=1; if(errors<8) $display("clock: expected %h got %h at %0t", clock_ref,clock_dut,$time); end
if (red_dut !== red_ref) begin bad=1; if(errors<8) $display("red: expected %h got %h at %0t", red_ref,red_dut,$time); end
if (yellow_dut !== yellow_ref) begin bad=1; if(errors<8) $display("yellow: expected %h got %h at %0t", yellow_ref,yellow_dut,$time); end
if (green_dut !== green_ref) begin bad=1; if(errors<8) $display("green: expected %h got %h at %0t", green_ref,green_dut,$time); end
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
repeat(240)tick();
for(i=0;i<6;i=i+1)begin
 while(!green_ref)tick();repeat(i+1)tick();pass_request=1;tick();pass_request=0;repeat(15)tick();
end
for(i=0;i<800;i=i+1)begin pass_request=(i%17==0 || i%53<6);tick();if(i==389)reset_again();end
completed=1; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) $display("TIMEOUT: test did not complete");
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule
