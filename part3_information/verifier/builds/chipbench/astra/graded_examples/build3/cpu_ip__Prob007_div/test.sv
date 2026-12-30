`timescale 1ns/1ps
module tb;
reg clk = 0;
reg rst;
reg signed_div_i;
reg [31:0] opdata1_i;
reg [31:0] opdata2_i;
reg start_i;
reg annul_i;
wire [63:0] result_o_ref, result_o_dut;
wire ready_o_ref, ready_o_dut;
RefModule reference(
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
TopModule candidate(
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
reg checking=1;
reg [31:0] rng=32'hc0ffee37;
function automatic [31:0] rnd;
  begin
    rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5); rnd=rng;
  end
endfunction
task check;
  begin
    if(checking) begin
    samples=samples+1;
    if ((result_o_dut !== result_o_ref) ||
        (ready_o_dut !== ready_o_ref)) begin
      errors=errors+1;
      if (errors<=6) $display("Mismatch at t=%0t, sample=%0d", $time, samples);
    end
    end
  end
endtask
// Inputs change with the clock low; sample both before and after active edges.
task tick;
  begin
    #2; check(); #2; clk=1; #1; check();
    #4; clk=0; #1; check();
  end
endtask
task reset_dut;
  begin
    if(samples==0) checking=0;
    rst=1; #1; 
    repeat (2) tick(); checking=1; check();
    rst=0; #1; check();
  end
endtask

task transaction(input [31:0] aa,bb,input signed_mode,input integer hold_cycles);
 integer n;
 begin
 opdata1_i=aa;opdata2_i=bb;signed_div_i=signed_mode;annul_i=0;start_i=1;tick();
 for(n=0;n<(bb==0?2:34);n=n+1)tick();
 repeat(hold_cycles)tick();start_i=0;tick();tick();
 end
endtask

integer i,j,k;
initial begin
  #1;
  rst=0; signed_div_i=0; opdata1_i=0; opdata2_i=0; start_i=0; annul_i=0;
 #1;
reset_dut();
transaction(0,1,0,0);transaction(1,1,0,3);transaction(7,3,0,2);transaction(32'h7fffffff,1,0,1);
transaction(-17,5,1,4);transaction(17,-5,1,2);transaction(-17,-5,1,0);transaction(32'h80000001,7,1,1);
transaction(123,0,0,4);transaction(-17,0,1,2);transaction(31,32'hffffffff,0,2);
for(i=0;i<120;i=i+1)begin
 transaction(rnd()&32'h7fffffff,rnd()&32'h7fffffff,0,i%5);
 transaction(rnd()|1,rnd()|1,1,i%3);
end
// Cancellation at different iteration positions, followed by a new operation.
for(i=0;i<32;i=i+1)begin
 signed_div_i=0;opdata1_i=11111;opdata2_i=7;start_i=1;annul_i=0;tick();repeat(i)tick();
 annul_i=1;tick();start_i=0;annul_i=0;repeat(36)tick();transaction(37,4,0,0);
end
// Dropping start during work does not stop iterations, but discards the final result.
start_i=1;opdata1_i=100;opdata2_i=7;tick();start_i=0;repeat(38)tick();
start_i=1;tick();repeat(17)tick();reset_dut();start_i=0;repeat(38)tick();transaction(73,9,0,3);
  #2; check(); $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin $display("Mismatches: %0d in %0d samples", errors, samples); end
endmodule
