`timescale 1ns/1ps
module tb;
  reg [1:0] d0;
  reg [1:0] d1;
  reg [1:0] d2;
  reg [1:0] d3;
  reg [1:0] sel;
  wire [1:0] mux_out_ref;
  wire [1:0] mux_out_dut;
    integer s, a, b, c, d;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if (mux_out_ref !== mux_out_dut) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_ref));
  TopModule dut (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_dut));
  initial begin
    d0 = 2'd0;
    d1 = 2'd0;
    d2 = 2'd0;
    d3 = 2'd0;
    sel = 2'd0;
    for (s=0;s<4;s=s+1)
      for (a=0;a<4;a=a+1)
        for (b=0;b<4;b=b+1)
          for (c=0;c<4;c=c+1)
            for (d=0;d<4;d=d+1) begin
              sel=s[1:0]; d0=a[1:0]; d1=b[1:0]; d2=c[1:0]; d3=d[1:0];
              #1 check;
            end
    $finish;
  end
  final begin
    if (errors != 0) $display("Hint: first mismatch at %0t", first_error);
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
  initial begin
    #100000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
