`timescale 1ns/1ps
module tb;
  reg [1:0] d0=0;
  reg [1:0] d1=0;
  reg [1:0] d2=0;
  reg [1:0] d3=0;
  reg [1:0] sel=0;
  wire [1:0] mux_out_ref;
  wire [1:0] mux_out_dut;
  integer errors=0, samples=0;
  integer i,j,k;
  reg [31:0] seed=32'h58ab1e37;
  function automatic [31:0] rng;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  // Only X bits in the reference are wildcards; Z must match exactly.
  function automatic same(input [255:0] a,b, input integer n);
    integer bitno;
    begin same=1; for(bitno=0;bitno<n;bitno=bitno+1)
      if(a[bitno] !== 1'bx && a[bitno] !== b[bitno]) same=0;
    end
  endfunction

  RefModule ref_inst(.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_ref));
  TopModule dut_inst(.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_dut));


  task check;
    begin
      samples=samples+1;
      if (!same(mux_out_ref, mux_out_dut, 2)) begin
        errors=errors+1;
        if(errors<=8) $display("Mismatch at %0t", $time);
      end
      
    end
  endtask


  initial begin

for(i=0;i<1024;i=i+1) begin {d0,d1,d2,d3,sel}=i; #2; check; end
    #12; $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
