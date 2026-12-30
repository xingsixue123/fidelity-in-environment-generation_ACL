`timescale 1ns/1ps
module tb;
reg clk = 0;
reg rst_n;
reg [7:0] a;
reg [7:0] b;
reg [7:0] c;
wire [7:0] d_ref, d_dut;
RefModule reference(
    .clk(clk),
    .rst_n(rst_n),
    .a(a),
    .b(b),
    .c(c),
    .d(d_ref)
);
TopModule candidate(
    .clk(clk),
    .rst_n(rst_n),
    .a(a),
    .b(b),
    .c(c),
    .d(d_dut)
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
    if ((d_dut !== d_ref)) begin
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
  rst_n=1; a=0; b=0; c=0;
 #1;
reset_dut();
for(i=0;i<256;i=i+1) begin
 a=i;b=255-i;c=128;tick(); a=255-i;b=128;c=i;tick(); a=128;b=i;c=255-i;tick();
 a=i;b=i;c=i;tick();
end
for(i=0;i<800;i=i+1) begin a=rnd();b=rnd();c=rnd();tick();if(i%103==0)reset_dut();end
  #2; check(); $finish;
end
initial begin #20000000; $display("TIMEOUT"); $finish; end
final begin $display("Mismatches: %0d in %0d samples", errors, samples); end
endmodule

`ifndef TB_SLAVE_MOD_PROVIDED
`define TB_SLAVE_MOD_PROVIDED
module slave_mod(input clk,rst_n,input [7:0] a,b,output reg [7:0] c_out);
 always @(posedge clk or negedge rst_n)if(!rst_n)c_out<=0;else c_out<=(a<b)?a:b;
endmodule
`endif
