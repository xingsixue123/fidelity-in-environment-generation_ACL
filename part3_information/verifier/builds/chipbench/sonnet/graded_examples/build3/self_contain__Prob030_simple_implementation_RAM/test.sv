`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;

  reg        rst_n = 1'b1;
  reg        read_en = 1'b0, write_en = 1'b0;
  reg  [7:0] read_addr = 8'd0, write_addr = 8'd0;
  reg  [3:0] write_data = 4'd0;
  wire [3:0] rd_ref, rd_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en),
                   .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(rd_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en),
                   .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(rd_dut));

  reg [31:0] seed = 32'h5EED0030;
  integer errors = 0;
  integer samples = 0;

  function automatic bit same(input [3:0] r, input [3:0] d);
    integer i;
    begin
      if ((^r) !== 1'bx) same = (r === d);
      else begin
        same = 1'b1;
        for (i = 0; i < 4; i = i + 1)
          if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) same = 1'b0;
      end
    end
  endfunction

  task automatic check;
    begin
      samples = samples + 1;
      if (!same(rd_ref, rd_dut)) begin
        errors = errors + 1;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst_n=%b re=%b we=%b ra=%0d wa=%0d wd=%h ref=%h dut=%h", $time, rst_n,
                   read_en, write_en, read_addr, write_addr, write_data, rd_ref, rd_dut);
      end
    end
  endtask

  always @(posedge clk) begin
    #1 check;
    #2 check;
    #6 check;
  end

  // One cycle of stimulus.  Addresses are always inside 0..7 (the depth is 8).
  task automatic cyc(input r, input re, input [2:0] ra, input we, input [2:0] wa, input [3:0] wd);
    begin
      @(posedge clk); #2;
      read_en = re; read_addr = {5'd0, ra}; write_en = we; write_addr = {5'd0, wa}; write_data = wd;
      rst_n = r;    // assigned last: when reset is released, write_en is already stable (0)
    end
  endtask
  task automatic rd(input [2:0] a);
    cyc(1, 1, a, 0, 0, $random(seed));
  endtask
  task automatic wr(input [2:0] a, input [3:0] d);
    cyc(1, 0, $random(seed), 1, a, d);
  endtask
  task automatic idle(input integer n);
    integer j;
    begin
      for (j = 0; j < n; j = j + 1) cyc(1, 0, $random(seed), 0, $random(seed), $random(seed));
    end
  endtask
  // reset held for n edges (n>=1).  Random read/write activity during reset (reset has priority over writes),
  // but write_en is low in the cycle in which reset is released.
  task automatic rst(input integer n);
    integer j;
    reg [31:0] q;
    begin
      for (j = 0; j < n; j = j + 1) begin
        q = $random(seed);
        cyc(0, q[0], q[3:1], q[4], q[7:5], q[11:8]);
      end
      cyc(1, 0, 3'd0, 0, 3'd0, 4'd0);                // release (no write/read in this cycle)
    end
  endtask
  // as rst() but asserted mid cycle at +6
  task automatic rst_late(input integer n);
    integer j;
    reg [31:0] q;
    begin
      @(posedge clk); #6;
      rst_n = 1'b0; read_en = $random(seed); write_en = 1'b0;
      for (j = 0; j < n; j = j + 1) begin
        q = $random(seed);
        cyc(0, q[0], q[3:1], q[4], q[7:5], q[11:8]);
      end
      cyc(1, 0, 3'd0, 0, 3'd0, 4'd0);
    end
  endtask
  task automatic sweep;  // read every address back to back, then idle gap
    integer a;
    begin
      for (a = 0; a < 8; a = a + 1) rd(a[2:0]);
      idle(2);
    end
  endtask

  integer k, a, b;
  reg [31:0] r;
  initial begin
    #1 rst_n = 1'b0;
    cyc(0, 0, 0, 0, 0, 0); cyc(0, 1, 3, 1, 3, 4'hF);
    cyc(0, 0, 0, 0, 0, 0);
    cyc(1, 0, 0, 0, 0, 0);
    // contents must start at 0000 after reset
    sweep;
    for (a = 7; a >= 0; a = a - 1) rd(a[2:0]);
    // read_data must hold when read_en is low
    wr(3'd5, 4'hA); idle(2); rd(3'd5); idle(3); rd(3'd1); idle(3);
    // write every location with distinct data, read back in different orders
    for (a = 0; a < 8; a = a + 1) wr(a[2:0], a[3:0] + 4'd8);
    sweep;
    for (a = 7; a >= 0; a = a - 1) rd(a[2:0]);
    for (a = 0; a < 8; a = a + 1) rd((a * 3) % 8);
    // overwrite and read back
    for (a = 0; a < 8; a = a + 1) wr(a[2:0], ~(a[3:0] + 4'd8));
    sweep;
    // reading with read_en low must not change the output even when addresses change
    for (a = 0; a < 8; a = a + 1) cyc(1, 0, a[2:0], 0, a[2:0], 4'h3);
    // simultaneous read and write: different addresses, same address (read sees the old contents)
    for (a = 0; a < 8; a = a + 1) cyc(1, 1, a[2:0], 1, a[2:0], 4'h1 + a[3:0]);   // same address
    sweep;
    for (a = 0; a < 8; a = a + 1) cyc(1, 1, a[2:0], 1, a[2:0] + 3'd1, 4'h5 ^ a[3:0]);  // neighbouring
    sweep;
    for (a = 0; a < 8; a = a + 1) cyc(1, 1, a[2:0], 1, a[2:0], 4'h0);            // write zero over data
    sweep;
    // write with write_en low must not change memory
    for (a = 0; a < 8; a = a + 1) wr(a[2:0], 4'hC);
    for (a = 0; a < 8; a = a + 1) cyc(1, 0, 3'd0, 0, a[2:0], 4'h9);
    sweep;
    // read-after-write next cycle and write/read same address on consecutive cycles
    wr(3'd2, 4'h7); rd(3'd2); wr(3'd2, 4'h8); rd(3'd2); rd(3'd2);
    cyc(1, 1, 3'd2, 1, 3'd2, 4'hD); cyc(1, 1, 3'd2, 1, 3'd2, 4'hE); cyc(1, 1, 3'd2, 0, 3'd2, 4'hE); idle(1);
    // resets with non-zero memory content and non-zero read_data
    for (a = 0; a < 8; a = a + 1) wr(a[2:0], 4'h9 ^ a[3:0]);
    rd(3'd3); rst(1); sweep;                       // reset: read_data cleared immediately, memory cleared
    for (a = 0; a < 8; a = a + 1) wr(a[2:0], 4'hF);
    rd(3'd7); idle(1); rst(2); rd(3'd7); idle(1); sweep;
    for (a = 0; a < 8; a = a + 1) wr(a[2:0], 4'h6 + a[3:0]);
    rd(3'd4); rst_late(1); sweep;
    for (a = 0; a < 8; a = a + 1) wr(a[2:0], 4'h2 + a[3:0]);
    rd(3'd6); rst_late(3); rd(3'd6); sweep;
    // reset with the odd/even locations only
    for (a = 1; a < 8; a = a + 2) wr(a[2:0], 4'hB);
    rst(1); sweep;
    for (a = 0; a < 8; a = a + 2) wr(a[2:0], 4'hB);
    rst(1); sweep;
    // write at the same edge where reset is asserted (reset has priority) -> reads after reset must be 0
    for (a = 0; a < 8; a = a + 1) begin
      wr((a[2:0] + 3'd1), 4'h8);
      @(posedge clk); #2; rst_n = 1'b0; write_en = 1'b1; write_addr = a; write_data = 4'hE; read_en = 1'b1; read_addr = a;
      cyc(0, 1, a[2:0], 0, a[2:0], 4'h0);
      cyc(1, 0, 3'd0, 0, 3'd0, 4'd0);
      sweep;
    end
    // random phase
    for (k = 0; k < 7000; k = k + 1) begin
      r = $random(seed);
      case (r[7:0])
        8'd0, 8'd1: begin rst(1 + r[9:8]); sweep; end
        8'd2:       begin rst_late(1 + r[9:8]); for (b = 0; b < 3; b = b + 1) rd($random(seed)); end
        default: begin
          if (r[23:16] < 8'd90)       cyc(1, r[8], r[11:9], r[12], r[15:13], r[27:24]);
          else if (r[23:16] < 8'd170) cyc(1, r[8], r[11:9], r[12], r[11:9], r[27:24]);   // same address
          else if (r[23:16] < 8'd210) cyc(1, 1'b1, r[11:9], 1'b1, r[15:13], r[27:24]);
          else                         cyc(1, r[8], r[11:9], 1'b0, r[15:13], r[27:24]);
        end
      endcase
    end
    sweep;
    @(posedge clk); #20;
    $finish;
  end

  initial begin #100_000_000; $display("TIMEOUT"); $finish; end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
