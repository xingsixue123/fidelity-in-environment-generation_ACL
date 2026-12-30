`timescale 1ns/1ps
module tb;
reg clk = 0;
reg rst_n;
reg [7:0] data_in;
reg valid_a;
reg ready_b;
wire ready_a_ref, ready_a_dut;
wire valid_b_ref, valid_b_dut;
wire [9:0] data_out_ref, data_out_dut;
RefModule reference(
    .clk(clk),
    .rst_n(rst_n),
    .data_in(data_in),
    .valid_a(valid_a),
    .ready_b(ready_b),
    .ready_a(ready_a_ref),
    .valid_b(valid_b_ref),
    .data_out(data_out_ref)
);
TopModule candidate(
    .clk(clk),
    .rst_n(rst_n),
    .data_in(data_in),
    .valid_a(valid_a),
    .ready_b(ready_b),
    .ready_a(ready_a_dut),
    .valid_b(valid_b_dut),
    .data_out(data_out_dut)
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
    if ((ready_a_dut !== ready_a_ref) ||
        (valid_b_dut !== valid_b_ref) ||
        (data_out_dut !== data_out_ref)) begin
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
  rst_n=1; data_in=0; valid_a=0; ready_b=0;
 #1;
reset_dut();
ready_b=1;valid_a=1;for(i=0;i<80;i=i+1)begin data_in=(i<8)?255:i;tick();end
for(i=0;i<16;i=i+1)begin
 ready_b=0;valid_a=1;repeat(12)begin data_in=rnd();tick();end
 valid_a=0;repeat(4)tick();ready_b=1;tick();
 valid_a=1;repeat(9)begin data_in=rnd();tick();end
end
for(i=0;i<2000;i=i+1)begin valid_a=rnd()%4!=0;ready_b=rnd()%3==0;data_in=rnd();tick();if(i%173==0)reset_dut();end
  #2; check(); $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin $display("Mismatches: %0d in %0d samples", errors, samples); end
endmodule
