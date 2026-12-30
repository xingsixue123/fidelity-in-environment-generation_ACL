`timescale 1ns/1ps
module tb;
reg clk = 0;
reg rst_n;
reg set;
reg [3:0] set_num;
wire zero_ref, zero_dut;
wire [3:0] number_ref, number_dut;
RefModule reference(
    .clk(clk),
    .rst_n(rst_n),
    .set(set),
    .set_num(set_num),
    .zero(zero_ref),
    .number(number_ref)
);
TopModule candidate(
    .clk(clk),
    .rst_n(rst_n),
    .set(set),
    .set_num(set_num),
    .zero(zero_dut),
    .number(number_dut)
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
    if ((zero_dut !== zero_ref) ||
        (number_dut !== number_ref)) begin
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
    
    rst_n=0; #1; check();
    repeat (2) tick(); checking=1; check();
    rst_n=1; #1; check();
  end
endtask

integer i,j,k;
initial begin
  #1;
  rst_n=1; set=0; set_num=0;
 #1;
reset_dut();
repeat(40)tick();
for(i=0;i<16;i=i+1) begin set=1;set_num=i;tick();set=0;repeat(19)tick();end
for(i=0;i<500;i=i+1) begin set=(rnd()%3==0);set_num=rnd();tick();if(i%53==0)reset_dut();end
  #2; check(); $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin $display("Mismatches: %0d in %0d samples", errors, samples); end
endmodule
