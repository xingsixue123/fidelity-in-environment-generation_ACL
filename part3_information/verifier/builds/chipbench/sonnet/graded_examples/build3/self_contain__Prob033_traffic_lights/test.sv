`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;

  reg rst_n = 1'b1;
  reg pass = 1'b0;
  wire [7:0] clock_ref, clock_dut;
  wire red_ref, yellow_ref, green_ref, red_dut, yellow_dut, green_dut;

  RefModule u_ref (.clk(clk), .rst_n(rst_n), .pass_request(pass), .clock(clock_ref),
                   .red(red_ref), .yellow(yellow_ref), .green(green_ref));
  TopModule u_dut (.clk(clk), .rst_n(rst_n), .pass_request(pass), .clock(clock_dut),
                   .red(red_dut), .yellow(yellow_dut), .green(green_dut));

  reg [31:0] seed = 32'h5EED0033;
  integer errors = 0;
  integer samples = 0;

  function automatic bit same(input [10:0] r, input [10:0] d);
    integer i;
    begin
      if ((^r) !== 1'bx) same = (r === d);
      else begin
        same = 1'b1;
        for (i = 0; i < 11; i = i + 1)
          if (r[i] !== 1'bx && r[i] !== 1'bz && r[i] !== d[i]) same = 1'b0;
      end
    end
  endfunction

  task automatic check;
    begin
      samples = samples + 1;
      if (!same({clock_ref, red_ref, yellow_ref, green_ref}, {clock_dut, red_dut, yellow_dut, green_dut})) begin
        errors = errors + 1;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst_n=%b pass=%b ref(clk,r,y,g)=%0d,%b%b%b dut=%0d,%b%b%b", $time, rst_n, pass,
                   clock_ref, red_ref, yellow_ref, green_ref, clock_dut, red_dut, yellow_dut, green_dut);
      end
    end
  endtask

  always @(posedge clk) begin
    #1 check;
    #2 check;
    #6 check;
  end

  task automatic cyc(input r, input p);
    begin
      @(posedge clk); #2;
      rst_n = r; pass = p;
    end
  endtask
  task automatic run(input integer n, input p);
    integer j;
    begin
      for (j = 0; j < n; j = j + 1) cyc(1, p);
    end
  endtask
  task automatic glitch(input p);
    begin
      @(posedge clk); #2;
      pass = p;
      rst_n = 1'b0;
      #4;
      rst_n = 1'b1;
    end
  endtask
  task automatic late_reset(input integer n, input p);
    integer j;
    begin
      @(posedge clk); #6;
      rst_n = 1'b0;
      for (j = 0; j < n; j = j + 1) cyc(0, p);
      cyc(1, p);
    end
  endtask
  task automatic reset_n(input integer n, input p);
    integer j;
    begin
      for (j = 0; j < n; j = j + 1) cyc(0, p);
      cyc(1, p);
    end
  endtask
  // wait (bounded) until the reference shows the given light and clock value (state right after an edge)
  task automatic wait_red(input integer v, input p);
    integer j;
    begin j = 0; while (!(red_ref === 1'b1 && clock_ref === v) && j < 200) begin cyc(1, p); j = j + 1; end end
  endtask
  task automatic wait_grn(input integer v, input p);
    integer j;
    begin j = 0; while (!(green_ref === 1'b1 && clock_ref === v) && j < 200) begin cyc(1, p); j = j + 1; end end
  endtask
  task automatic wait_yel(input integer v, input p);
    integer j;
    begin j = 0; while (!(yellow_ref === 1'b1 && clock_ref === v) && j < 200) begin cyc(1, p); j = j + 1; end end
  endtask

  integer i, k, n, v;
  reg [31:0] r;
  initial begin
    #1 rst_n = 1'b0;
    cyc(0, 0); cyc(0, 1); cyc(0, 0);
    cyc(1, 0);
    run(240, 0);                                   // start-up + three full cycles without request
    // single-cycle pedestrian request at every green clock value (one value per traffic cycle)
    for (v = 60; v >= 1; v = v - 1) begin
      wait_grn(v, 0);
      cyc(1, 1);                                   // request sampled at the next edge (clock == v)
      cyc(1, 0);
      run(20, 0);
    end
    // request exactly 1 cycle after the green phase begins, near the threshold 10/11/12
    for (v = 13; v >= 8; v = v - 1) begin
      wait_grn(v, 0);
      cyc(1, 1); cyc(1, 1); cyc(1, 1); cyc(1, 0);
      run(10, 0);
    end
    // two-cycle / long requests at different clock values
    for (v = 60; v >= 20; v = v - 7) begin
      wait_grn(v, 0); cyc(1, 1); cyc(1, 1); cyc(1, 0); run(5, 0);
    end
    for (v = 58; v >= 11; v = v - 9) begin
      wait_grn(v, 0); run(4, 1); cyc(1, 0); run(5, 0);
    end
    // request held high for the whole time (red, green, yellow) for several traffic cycles
    run(260, 1);
    run(30, 0);
    // request only during red or yellow (must have no effect on the following green)
    for (v = 10; v >= 1; v = v - 3) begin
      wait_red(v, 0); run(2, 1); cyc(1, 0); run(2, 0);
    end
    for (v = 5; v >= 1; v = v - 1) begin
      wait_yel(v, 0); cyc(1, 1); cyc(1, 0); run(3, 0);
    end
    wait_red(10, 1); run(10, 1); run(8, 0);                 // request held during the whole red phase
    wait_yel(5, 1); run(5, 1); run(5, 0);                   // ... and the whole yellow phase
    // request on the last green cycle (clock==1) and on the last red / yellow cycles
    wait_grn(1, 0); cyc(1, 1); cyc(1, 0); run(8, 0);
    wait_yel(1, 0); cyc(1, 1); cyc(1, 0); run(8, 0);
    wait_red(1, 0); cyc(1, 1); cyc(1, 0); run(8, 0);
    // reset at every offset after release (start-up, red, green, yellow) with and without a request
    for (i = 0; i < 82; i = i + 1) begin
      reset_n(1, 0);
      run(i, 0);
      case (i % 4)
        0: reset_n(1, 0);
        1: reset_n(2, 1);
        2: glitch(0);
        3: late_reset(1, 1);
      endcase
      run(14, 0);
    end
    // the same with pass_request held high all the time
    for (i = 0; i < 82; i = i + 3) begin
      reset_n(1, 1);
      run(i, 1);
      case ((i / 3) % 3)
        0: reset_n(1, 1);
        1: glitch(1);
        2: late_reset(2, 1);
      endcase
      run(12, 1);
    end
    // resets right at the phase boundaries
    wait_grn(1, 0); reset_n(1, 0); run(16, 0);
    wait_yel(1, 0); reset_n(1, 0); run(16, 0);
    wait_red(1, 0); reset_n(1, 0); run(16, 0);
    wait_grn(60, 0); reset_n(1, 1); run(16, 0);
    wait_grn(10, 1); reset_n(1, 1); run(16, 1);
    run(100, 0);
    // random phase: random requests (~1/40), rare resets
    for (k = 0; k < 8000; k = k + 1) begin
      r = $random(seed);
      case (r[8:0])
        9'd0:    cyc(0, r[12]);
        9'd1:    glitch(r[12]);
        9'd2:    late_reset(1 + r[13], r[12]);
        9'd3:    begin cyc(0, r[12]); cyc(0, r[13]); end
        default: cyc(1, (r[31:24] < 8'd6));
      endcase
      if (rst_n === 1'b0) cyc(1, r[14]);
    end
    // random with dense requests and rare resets
    for (k = 0; k < 3000; k = k + 1) begin
      r = $random(seed);
      if (r[7:0] == 8'd0) cyc(0, r[8]); else cyc(1, r[9] & r[10]);
      if (rst_n === 1'b0) cyc(1, 0);
    end
    run(80, 0);
    @(posedge clk); #20;
    $finish;
  end

  initial begin #200_000_000; $display("TIMEOUT"); $finish; end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
