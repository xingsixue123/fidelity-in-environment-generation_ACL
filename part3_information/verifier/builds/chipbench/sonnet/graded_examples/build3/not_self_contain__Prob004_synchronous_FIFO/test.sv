`timescale 1ns/1ps
// Testbench for the synchronous FIFO (WIDTH=8, DEPTH=16, single clock, async active-low reset).
// clk period 10 (posedge at 5,15,...). Inputs change at posedge+2; rst_n is asserted/released at +2, +7 or in
// a pulse that contains no clock edge (asynchronous check).  Outputs compared at +1,+3,+6,+9 of every cycle.
// rdata is only compared once a read has happened after the last reset (its value after reset is unspecified).

// Memory supplied by the environment (given verbatim in the task statement; candidates must not define it).
module dual_port_RAM #(parameter DEPTH = 16,
   parameter WIDTH = 8)(
 input wclk
,input wenc
,input [$clog2(DEPTH)-1:0] waddr
,input [WIDTH-1:0] wdata
,input rclk
,input renc
,input [$clog2(DEPTH)-1:0] raddr
,output reg [WIDTH-1:0] rdata
);

reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];

always @(posedge wclk) begin
    if(wenc)
        RAM_MEM[waddr] <= wdata;
end

always @(posedge rclk) begin
    if(renc)
        rdata <= RAM_MEM[raddr];
end

endmodule

module tb;
  localparam W = 8;
  localparam DEPTH_TB = 16;

  reg clk = 1'b0;
  always #5 clk = ~clk;

  reg           rst_n;
  reg           winc, rinc;
  reg  [W-1:0]  wdata;
  wire          wfull_ref, rempty_ref, wfull_dut, rempty_dut;
  wire [W-1:0]  rdata_ref, rdata_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                   .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                   .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));

  integer errors  = 0;
  integer samples = 0;

  // true once a read has been accepted since the last reset (rdata defined by the spec from then on)
  reg rd_valid = 1'b0;
  always @(negedge rst_n) rd_valid <= 1'b0;
  always @(posedge clk) if (rst_n === 1'b1 && rinc === 1'b1 && rempty_ref === 1'b0) rd_valid <= 1'b1;

  // reference bits that are X/Z are don't-care (before the first reset)
  function automatic bit same(input [W+1:0] r, input [W+1:0] dd);
    integer i;
    begin
      same = 1'b1;
      for (i = 0; i < W+2; i = i + 1)
        if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== dd[i]) same = 1'b0;
    end
  endfunction

  task automatic check;
    reg [W+1:0] rr, dd;
    begin
      samples = samples + 1;
      rr = {wfull_ref, rempty_ref, rdata_ref};
      dd = {wfull_dut, rempty_dut, rdata_dut};
      if (!rd_valid) begin rr[W-1:0] = {W{1'bx}}; end
      if (!same(rr, dd)) begin
        errors = errors + 1;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst_n=%b winc=%b rinc=%b wdata=%h | ref full=%b empty=%b rdata=%h | dut full=%b empty=%b rdata=%h",
                   $time, rst_n, winc, rinc, wdata, wfull_ref, rempty_ref, rdata_ref, wfull_dut, rempty_dut, rdata_dut);
      end
    end
  endtask

  always @(posedge clk) begin
    #1 check;
    #2 check;
    #3 check;
    #3 check;
  end
  // also sample right after asynchronous reset events (rst_n changes are not on clock edges)
  always @(rst_n) begin
    #0.5 check;
  end

  // ------------------------------------------------------------------------------------
  reg [31:0] seed = 32'h2468_ACE1;
  reg [31:0] r;
  integer i, j, k, lvl;

  function automatic [W-1:0] rdat(input integer dummy);
    reg [31:0] x;
    begin
      x = $random(seed);
      case (x[4:0])
        5'd0: rdat = 8'h00;
        5'd1: rdat = 8'hFF;
        default: rdat = x[15:8];
      endcase
    end
  endfunction

  // one cycle: at posedge+2 apply winc/rinc/wdata and rst_n=r2, at +7 rst_n=r7
  task automatic cyc(input r2, input r7, input w, input rd);
    begin
      @(posedge clk); #2;
      winc = w; rinc = rd; wdata = rdat(0); rst_n = r2;
      #5 rst_n = r7;
    end
  endtask
  task automatic op(input w, input rd);
    begin cyc(1'b1, 1'b1, w, rd); end
  endtask

  // reset with FIFO content in flight: hold n edges
  task automatic do_reset(input integer n, input w, input rd);
    integer q;
    begin
      for (q = 0; q < n; q = q + 1) cyc(1'b0, 1'b0, w, rd);
      cyc(1'b1, 1'b1, 1'b0, 1'b0);
    end
  endtask

  // random traffic: pw / pr are probabilities in 1/16
  task automatic traffic(input integer n, input integer pw, input integer pr);
    integer q;
    reg [31:0] x;
    begin
      for (q = 0; q < n; q = q + 1) begin
        x = $random(seed);
        op((x[3:0] < pw), (x[7:4] < pr));
      end
    end
  endtask

  initial begin
    rst_n = 1'b1; winc = 1'b0; rinc = 1'b0; wdata = 8'h00;
    #2 rst_n = 1'b0;                               // asynchronous assertion before the first edge
    winc = 1'b1; rinc = 1'b1; wdata = 8'hAA;
    cyc(1'b0, 1'b0, 1'b1, 1'b1);
    cyc(1'b0, 1'b0, 1'b0, 1'b0);
    cyc(1'b1, 1'b1, 1'b0, 1'b0);
    // empty FIFO: read attempts must be ignored
    op(1'b0, 1'b1); op(1'b0, 1'b1); op(1'b0, 1'b0);

    // ---- fill exactly to full, then keep trying to write (ignored), then read everything back and keep reading
    for (i = 0; i < DEPTH_TB; i = i + 1) op(1'b1, 1'b0);
    for (i = 0; i < 5; i = i + 1)        op(1'b1, 1'b0);
    for (i = 0; i < 3; i = i + 1)        op(1'b0, 1'b0);
    for (i = 0; i < DEPTH_TB; i = i + 1) op(1'b0, 1'b1);
    for (i = 0; i < 5; i = i + 1)        op(1'b0, 1'b1);
    op(1'b0, 1'b0);

    // ---- every fill level: reset, write L, then one simultaneous read+write, then read+write again, then drain
    for (lvl = 0; lvl <= DEPTH_TB; lvl = lvl + 1) begin
      do_reset(1, 1'b0, 1'b0);
      for (i = 0; i < lvl; i = i + 1) op(1'b1, 1'b0);
      op(1'b1, 1'b1);
      op(1'b1, 1'b1);
      op(1'b0, 1'b0);
      op(1'b1, 1'b1);
      for (i = 0; i < DEPTH_TB + 2; i = i + 1) op(1'b0, 1'b1);
    end

    // ---- half-full (several fill levels) running in lock-step many times around the pointer wrap
    do_reset(1, 1'b0, 1'b0);
    for (i = 0; i < 8; i = i + 1) op(1'b1, 1'b0);
    for (i = 0; i < 300; i = i + 1) op(1'b1, 1'b1);
    for (i = 0; i < 8; i = i + 1) op(1'b0, 1'b1);
    // full and then lock-step read+write at the full level
    for (i = 0; i < DEPTH_TB; i = i + 1) op(1'b1, 1'b0);
    for (i = 0; i < 100; i = i + 1) op(1'b1, 1'b1);
    for (i = 0; i < DEPTH_TB + 1; i = i + 1) op(1'b0, 1'b1);
    // almost-full / almost-empty oscillation
    for (i = 0; i < DEPTH_TB - 1; i = i + 1) op(1'b1, 1'b0);
    for (i = 0; i < 40; i = i + 1) begin op(1'b1, 1'b0); op(1'b0, 1'b1); end
    for (i = 0; i < 40; i = i + 1) begin op(1'b1, 1'b0); op(1'b1, 1'b0); op(1'b0, 1'b1); op(1'b0, 1'b1); end
    for (i = 0; i < DEPTH_TB + 1; i = i + 1) op(1'b0, 1'b1);
    for (i = 0; i < 40; i = i + 1) begin op(1'b1, 1'b0); op(1'b0, 1'b1); op(1'b0, 1'b1); end

    // ---- random traffic with various write/read probabilities (cover all fill levels, many wraps)
    traffic(1500, 8, 8);
    traffic(800, 12, 4);
    traffic(800, 4, 12);
    traffic(800, 15, 15);
    traffic(800, 16, 6);
    traffic(800, 6, 16);
    traffic(800, 3, 3);

    // ---- resets in the middle of operation, with different FIFO states in flight
    for (j = 0; j < 40; j = j + 1) begin
      r = $random(seed);
      traffic(5 + r[4:0] * 2, 10, 5);                   // some content (sometimes full)
      case (j % 5)
        0: cyc(1'b0, 1'b0, r[8], r[9]);                  // assert at +2, hold 1 edge
        1: cyc(1'b1, 1'b0, r[8], r[9]);                  // assert at +7
        2: cyc(1'b0, 1'b1, r[8], r[9]);                  // pulse +2..+7 with no clock edge
        3: begin                                         // pulse in the middle of the cycle
             @(posedge clk); #2; winc = r[8]; rinc = r[9]; wdata = rdat(0); rst_n = 1'b1;
             #1 rst_n = 1'b0; #3 rst_n = 1'b1; #4;
           end
        default: begin cyc(1'b0, 1'b0, r[8], r[9]); cyc(1'b0, 1'b0, r[10], r[11]); cyc(1'b0, 1'b1, r[12], r[13]); end
      endcase
      // after reset: empty and not full; immediately read/write
      op(r[14], r[15]);
      op(r[16], r[17]);
      op(1'b1, 1'b0);
      op(1'b0, 1'b1);
      op(1'b0, 1'b1);
      traffic(10, 8, 8);
    end
    // reset while full, then fill again
    for (i = 0; i < DEPTH_TB + 3; i = i + 1) op(1'b1, 1'b0);
    cyc(1'b0, 1'b0, 1'b1, 1'b1);
    cyc(1'b1, 1'b1, 1'b1, 1'b0);
    for (i = 0; i < DEPTH_TB + 3; i = i + 1) op(1'b1, 1'b0);
    for (i = 0; i < DEPTH_TB + 3; i = i + 1) op(1'b0, 1'b1);

    // ---- final long random run with random reset events
    for (k = 0; k < 6000; k = k + 1) begin
      r = $random(seed);
      if (r[15:9] == 7'd0)       cyc(1'b0, 1'b0, r[0], r[1]);
      else if (r[15:9] == 7'd1)  cyc(1'b1, 1'b0, r[0], r[1]);
      else if (r[15:9] == 7'd2)  cyc(1'b0, 1'b1, r[0], r[1]);
      else begin
        case (k / 1000)
          0: op(r[3:0] < 9,  r[7:4] < 7);
          1: op(r[3:0] < 13, r[7:4] < 6);
          2: op(r[3:0] < 5,  r[7:4] < 12);
          3: op(r[3:0] < 8,  r[7:4] < 8);
          4: op(r[3:0] < 15, r[7:4] < 15);
          default: op(r[3:0] < 7, r[7:4] < 9);
        endcase
      end
    end
    op(1'b0, 1'b0); op(1'b0, 1'b0);
    @(posedge clk); #12;
    $finish;
  end

  initial begin
    #10_000_000;
    $display("TIMEOUT");
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
