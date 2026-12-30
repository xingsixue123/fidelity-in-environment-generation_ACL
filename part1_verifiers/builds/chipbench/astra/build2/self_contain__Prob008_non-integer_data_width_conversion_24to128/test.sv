`timescale 1ns/1ps
module tb;
reg clk = 0;
reg rst_n = 0;
reg valid_in = 0;
reg [23:0] data_in = 0;
wire valid_out_ref;
wire valid_out_dut;
wire [127:0] data_out_ref;
wire [127:0] data_out_dut;
RefModule oracle(
    .clk(clk),
    .rst_n(rst_n),
    .valid_in(valid_in),
    .data_in(data_in),
    .valid_out(valid_out_ref),
    .data_out(data_out_ref)
);
TopModule dut(
    .clk(clk),
    .rst_n(rst_n),
    .valid_in(valid_in),
    .data_in(data_in),
    .valid_out(valid_out_dut),
    .data_out(data_out_dut)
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
 if (valid_out_dut !== valid_out_ref) begin bad=1; if(errors<8) $display("valid_out: expected %h got %h at %0t", valid_out_ref,valid_out_dut,$time); end
if (data_out_dut !== data_out_ref) begin bad=1; if(errors<8) $display("data_out: expected %h got %h at %0t", data_out_ref,data_out_dut,$time); end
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
valid_in=1;
for(i=0;i<192;i=i+1)begin data_in={8'(3*i),8'(3*i+1),8'(3*i+2)};tick();end
for(i=0;i<1600;i=i+1)begin valid_in=(rnd()%3!=0);data_in=rnd();tick();if(i%223==0)reset_again();end
valid_in=0;repeat(5)tick();
completed=1; $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin
 if(!completed) $display("TIMEOUT: test did not complete");
 $display("Mismatches: %0d in %0d samples",errors,samples);
end
endmodule
