`timescale 1ns/1ps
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
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg rst_n = 1'b0;
  reg winc = 1'b0;
  reg rinc = 1'b0;
  reg [7:0] wdata = 8'd0;
  wire wfull_r, wfull_d;
  wire rempty_r, rempty_d;
  wire [7:0] rdata_r, rdata_d;

  // rdata is only defined once a read has been performed since the last reset
  reg rd_valid = 1'b0;
  always @(posedge clk) begin
    if (!rst_n) rd_valid <= 1'b0;
    else if (rinc && !rempty_r) rd_valid <= 1'b1;
  end
  wire [9:0] CM = {2'b11, {8{rd_valid && rst_n}}};
  integer wcnt = 0;
  task wr1(input [7:0] d); begin winc = 1; wdata = d; cyc; winc = 0; end endtask

  RefModule ref0 (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_r), .rempty(rempty_r), .rdata(rdata_r));
  TopModule dut (.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_d), .rempty(rempty_d), .rdata(rdata_d));
  wire [9:0] rv = {wfull_r, rempty_r, rdata_r};
  wire [9:0] dv = {wfull_d, rempty_d, rdata_d};
  reg rseen = 1'b0;
  always @(posedge clk) rseen <= (rst_n == 1'b0);
  wire rst_pend = (rst_n == 1'b0) && !rseen;
  wire [9:0] cmask = rst_pend ? 10'b0 : (CM);
  integer errors = 0, samples = 0;
  integer erra [0:0];
  integer ai_;
  initial for (ai_ = 0; ai_ < 0; ai_ = ai_ + 1) erra[ai_] = 0;
  reg chk_en = 1'b1;
  reg [9:0] rm, dm;
  task do_check;
    begin
      if (chk_en) begin
        samples = samples + 1;
        rm = rv | ~cmask; dm = dv | ~cmask;
        if (rm !== (rm ^ dm ^ rm)) begin
          errors = errors + 1;
          if (errors <= 8) $display("MISMATCH t=%0t ref=%h dut=%h mask=%h", $time, rv, dv, cmask);
        end
      end
    end
  endtask
  always @(posedge clk) begin
    #1 do_check;
    #2 do_check;
    #3 do_check;
    #3 do_check;
  end
  function integer best_err(input integer dummy);
    integer b, q;
    begin
      b = errors;
      for (q = 0; q < 0; q = q + 1) if (erra[q] < b) b = erra[q];
      best_err = b;
    end
  endfunction
  task cyc; begin @(posedge clk); #2; end endtask
  task ncyc(input integer n); begin repeat (n) cyc; end endtask
  initial begin

    integer i, k, pw, pr, ph;
    // reset (3 cycles), then release
    ncyc(3); rst_n = 1; ncyc(2);
    // read from empty
    rinc = 1; ncyc(3); rinc = 0; ncyc(1);
    // fill: 16 writes, then 3 more attempts while full
    for (i = 0; i < 19; i = i + 1) begin winc = 1; wdata = 8'h10 + i * 7; cyc; end
    winc = 0; ncyc(2);
    // drain: 16 reads, then 3 attempts while empty
    for (i = 0; i < 19; i = i + 1) begin rinc = 1; cyc; end
    rinc = 0; ncyc(2);
    // alternating single write / single read
    for (i = 0; i < 40; i = i + 1) begin winc = 1; wdata = $urandom; cyc; winc = 0; rinc = 1; cyc; rinc = 0; end
    // simultaneous read+write when empty
    winc = 1; rinc = 1; wdata = 8'hA1; cyc; wdata = 8'hA2; cyc; wdata = 8'hA3; cyc; winc = 0; rinc = 0; ncyc(2);
    // fill completely, then simultaneous read+write while full
    for (i = 0; i < 20; i = i + 1) begin winc = 1; rinc = 0; wdata = $urandom; cyc; end
    winc = 1; rinc = 1; wdata = 8'hB1; cyc; wdata = 8'hB2; cyc; wdata = 8'hB3; cyc; winc = 0; rinc = 0; ncyc(2);
    for (i = 0; i < 20; i = i + 1) begin rinc = 1; cyc; end
    rinc = 0; ncyc(2);
    // random traffic with changing write/read probability
    for (k = 0; k < 60; k = k + 1) begin
      case ($urandom % 4)
        0: begin pw = 80; pr = 30; end
        1: begin pw = 30; pr = 80; end
        2: begin pw = 50; pr = 50; end
        default: begin pw = 95; pr = 95; end
      endcase
      ph = 30 + $urandom % 120;
      for (i = 0; i < ph; i = i + 1) begin
        winc = (($urandom % 100) < pw); rinc = (($urandom % 100) < pr); wdata = $urandom; cyc;
      end
      if (($urandom % 6) == 0) begin
        // reset (held over at least one clock edge) with traffic asserted
        rst_n = 0; ncyc(1 + $urandom % 3); rst_n = 1; winc = 0; rinc = 0; ncyc(1);
      end
    end
    winc = 0; rinc = 0; ncyc(3);
    ncyc(3);
    $finish;
  end
  final begin
    $display("Simulation finished at %0t ns", $time);
    $display("Mismatches: %0d in %0d samples", best_err(0), samples);
  end
endmodule
