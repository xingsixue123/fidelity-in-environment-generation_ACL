`timescale 1ns/1ps
module tb;
reg clk = 0;
reg rst_n;
reg valid_a;
reg data_a;
wire ready_a_ref, ready_a_dut;
wire valid_b_ref, valid_b_dut;
wire [5:0] data_b_ref, data_b_dut;
RefModule reference(
    .clk(clk),
    .rst_n(rst_n),
    .valid_a(valid_a),
    .data_a(data_a),
    .ready_a(ready_a_ref),
    .valid_b(valid_b_ref),
    .data_b(data_b_ref)
);
TopModule candidate(
    .clk(clk),
    .rst_n(rst_n),
    .valid_a(valid_a),
    .data_a(data_a),
    .ready_a(ready_a_dut),
    .valid_b(valid_b_dut),
    .data_b(data_b_dut)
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
        (data_b_dut !== data_b_ref)) begin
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
  rst_n=1; valid_a=0; data_a=0;
 #1;
reset_dut();
valid_a=1;data_a=1;reset_dut();
for(i=0;i<64;i=i+1)for(j=0;j<6;j=j+1)begin valid_a=1;data_a=i>>j;tick();if((i+j)%3==0)begin valid_a=0;data_a=~data_a;repeat(3)tick();end end
for(i=0;i<1500;i=i+1)begin valid_a=rnd()%4!=0;data_a=rnd();tick();if(i%113==0)reset_dut();end
valid_a=0;repeat(10)tick();
  #2; check(); $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin $display("Mismatches: %0d in %0d samples", errors, samples); end
endmodule
