`timescale 1ns/1ps
// Provided RAM (the evaluation supplies it; TopModule instantiates it).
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
  localparam W = 8, D = 16;

  reg clk = 0;
  always #5 clk = ~clk;                    // posedges at 5, 15, 25, ...

  reg rst_n = 1, winc = 0, rinc = 0;
  reg [W-1:0] wdata = 0;
  wire wfull_r, rempty_r, wfull_d, rempty_d;
  wire [W-1:0] rdata_r, rdata_d;

  RefModule #(.WIDTH(W), .DEPTH(D)) ref_i (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                                           .wfull(wfull_r), .rempty(rempty_r), .rdata(rdata_r));
  TopModule dut_i (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
                   .wfull(wfull_d), .rempty(rempty_d), .rdata(rdata_d));

  // ---------------------------------------------------------------- checker
  integer errors = 0, samples = 0;
  reg chk_en = 0;        // comparison enable (after the first reset)
  reg skip_cyc = 0;      // reset kind is not specified: skip the cycle in which rst_n was just asserted
  reg rd_valid = 0;      // rdata is determined: the last read attempt since reset was an accepted one

  task automatic check;
    begin
      if (chk_en && !skip_cyc) begin
        samples = samples + 1;
        if (wfull_r !== wfull_d || rempty_r !== rempty_d || (rd_valid && (rdata_r !== rdata_d))) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t wfull %b/%b rempty %b/%b rdata %h/%h (valid=%b)", $time,
                     wfull_r, wfull_d, rempty_r, rempty_d, rdata_r, rdata_d, rd_valid);
        end
      end
    end
  endtask

  always @(posedge clk) begin
    skip_cyc = 0;
    // rdata: defined by the accepted read at this edge and held until the next read attempt;
    // a rejected read (FIFO empty) leaves it open, and so does a reset.
    if (rst_n && rinc) rd_valid = !rempty_r;
    #4 check();
    #5 check();
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #20000000; $display("TIMEOUT"); $finish; end

  // ---------------------------------------------------------------- stimulus
  integer i, j, k, n;
  reg [W-1:0] dcnt = 8'h11;

  // one clock cycle with the given inputs (applied at posedge+1 of the previous edge)
  task automatic cyc(input w, input r, input [W-1:0] d);
    reg w2, r2;
    begin
      w2 = w; r2 = r;
      // simultaneous read+write when full is not specified by the prompt: never apply it
      if (w2 && r2 && wfull_r) begin if ($urandom & 1) w2 = 0; else r2 = 0; end
      winc = w2; rinc = r2; wdata = d;
      @(posedge clk); #1;
    end
  endtask

  task automatic wr(input integer cnt);   // cnt back-to-back writes of fresh data
    integer q;
    begin for (q = 0; q < cnt; q = q + 1) begin dcnt = dcnt + 8'd7; cyc(1, 0, dcnt); end end
  endtask
  task automatic rd(input integer cnt);
    integer q;
    begin for (q = 0; q < cnt; q = q + 1) cyc(0, 1, $urandom); end
  endtask
  task automatic idle(input integer cnt);
    integer q;
    begin for (q = 0; q < cnt; q = q + 1) cyc(0, 0, $urandom); end
  endtask
  task automatic both(input integer cnt);
    integer q;
    begin for (q = 0; q < cnt; q = q + 1) begin dcnt = dcnt + 8'd13; cyc(1, 1, dcnt); end end
  endtask
  task automatic rnd(input integer cnt, input integer pw, input integer pr);
    integer q;
    begin
      for (q = 0; q < cnt; q = q + 1) begin
        dcnt = $urandom;
        cyc(($urandom_range(0, 99) < pw), ($urandom_range(0, 99) < pr), dcnt);
      end
    end
  endtask
  // reset for 'ne' edges (applied at posedge+1), random inputs meanwhile
  task automatic do_reset(input integer ne);
    integer q;
    begin
      rst_n = 0; skip_cyc = 1; rd_valid = 0;
      for (q = 0; q < ne; q = q + 1) begin
        winc = $urandom; rinc = $urandom; wdata = $urandom;
        @(posedge clk); #1;
      end
      rst_n = 1;
    end
  endtask

  initial begin
    rst_n = 0; winc = 0; rinc = 0; wdata = 0;
    @(posedge clk); #1; @(posedge clk); #1;
    chk_en = 1;
    @(posedge clk); #1;
    rst_n = 1;
    idle(3);

    // --- reads on an empty FIFO
    rd(6); idle(2);
    // --- single write / single read, ordering
    wr(1); idle(1); rd(1); idle(2); rd(2);
    wr(1); rd(1); wr(1); rd(1); idle(1);
    // --- fill to the brim, overflow attempts, drain, underflow attempts
    wr(D); idle(2); wr(4); idle(3);
    rd(D); idle(2); rd(4); idle(2);
    // overflow attempts with the data varying, then partial drain / refill
    wr(D + 5); rd(3); wr(1); wr(2); rd(1); rd(D); rd(3);
    // --- read and write in the same cycle at every fill level (level 0 means empty)
    for (i = 0; i < D; i = i + 1) begin
      wr(i); both(6 + (i % 5)); rd(D + 2); idle(1);
    end
    // --- around the full boundary
    wr(D - 1); both(3); wr(1); idle(1); rd(1); wr(1); rd(1); rd(1); wr(1); wr(1); wr(1); rd(2);
    rd(D); idle(2);
    // --- fill, then alternate read / write at full
    wr(D);
    for (i = 0; i < 12; i = i + 1) begin rd(1); wr(1); end
    for (i = 0; i < 12; i = i + 1) begin wr(1 + (i % 3)); rd(1); end
    rd(D + 1);
    // --- wrap-around: many passes through the memory with a steady level
    wr(3);
    for (i = 0; i < 80; i = i + 1) both(1);
    rd(5);
    wr(D - 1);
    for (i = 0; i < 60; i = i + 1) both(1);
    rd(D);
    // --- random traffic at various densities
    rnd(600, 100, 100);
    rnd(600, 50, 50);
    rnd(600, 10, 10);
    rnd(800, 80, 40);
    rnd(800, 40, 80);
    rnd(800, 95, 5);
    rnd(800, 5, 95);
    rnd(800, 100, 50);
    rnd(800, 50, 100);
    rnd(600, 100, 0); rnd(100, 0, 100);
    rnd(500, 30, 30);
    // --- bursty traffic
    for (i = 0; i < 60; i = i + 1) begin
      n = $urandom_range(1, 25); wr(n);
      n = $urandom_range(0, 4); idle(n);
      n = $urandom_range(1, 25); rd(n);
      n = $urandom_range(0, 3); idle(n);
      if ($urandom_range(0, 3) == 0) both($urandom_range(1, 10));
    end
    // --- reset in the middle of operations at several fill levels
    for (i = 0; i < 40; i = i + 1) begin
      k = $urandom_range(0, D + 3);
      wr(k);
      if (i % 3 == 0) both(3);
      if (i % 4 == 1) rd($urandom_range(0, 3));
      do_reset(1 + (i % 3));
      // right after reset: empty, then normal use
      case (i % 4)
        0: begin rd(3); wr(2); rd(3); end
        1: begin wr(D + 2); rd(D + 2); end
        2: begin both(4); rd(4); end
        3: begin rnd(100, 70, 60); end
      endcase
    end
    // reset while random traffic is running (inputs keep toggling over the reset)
    for (i = 0; i < 30; i = i + 1) begin
      rnd($urandom_range(5, 120), 60 + (i % 4) * 10, 40 + (i % 3) * 20);
      do_reset(1 + $urandom_range(0, 2));
      rnd($urandom_range(5, 60), 70, 60);
    end
    // long random run with randomly chosen densities and occasional resets
    for (i = 0; i < 60; i = i + 1) begin
      rnd($urandom_range(100, 700), $urandom_range(0, 10) * 10, $urandom_range(0, 10) * 10);
      if ($urandom_range(0, 5) == 0) do_reset(1 + $urandom_range(0, 3));
    end
    // final long random run
    rnd(3000, 60, 55);
    rnd(2000, 85, 85);
    idle(5);
    $finish;
  end
endmodule
