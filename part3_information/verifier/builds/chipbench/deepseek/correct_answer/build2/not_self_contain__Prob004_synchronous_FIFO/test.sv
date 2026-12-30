`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial begin forever #5 clk = ~clk; end

  reg rst_n;
  reg winc;
  reg rinc;
  reg [7:0] wdata;
  wire wfull_ref, wfull_dut;
  wire rempty_ref, rempty_dut;
  wire [7:0] rdata_ref, rdata_dut;

  integer errors = 0;
  integer samples = 0;
  reg check_en = 0;

  task check;
    begin
      if (check_en) begin
        samples = samples + 1;
        if ({wfull_ref, rempty_ref, rdata_ref} !== {wfull_dut, rempty_dut, rdata_dut}) begin
          errors = errors + 1;
          if (errors <= 10) $display("MISMATCH t=%0t ref=%h dut=%h", $time, {wfull_ref, rempty_ref, rdata_ref}, {wfull_dut, rempty_dut, rdata_dut});
        end
      end
    end
  endtask

  RefModule #(.WIDTH(8), .DEPTH(16)) ref_module (
      .clk(clk),
      .rst_n(rst_n),
      .winc(winc),
      .rinc(rinc),
      .wdata(wdata),
      .wfull(wfull_ref),
      .rempty(rempty_ref),
      .rdata(rdata_ref)
  );
  TopModule #(.WIDTH(8), .DEPTH(16)) dut (
      .clk(clk),
      .rst_n(rst_n),
      .winc(winc),
      .rinc(rinc),
      .wdata(wdata),
      .wfull(wfull_dut),
      .rempty(rempty_dut),
      .rdata(rdata_dut)
  );

  always @(posedge clk or negedge clk) begin
    #1; check;
  end

  initial begin
    rst_n = 0;
    winc = 0;
    rinc = 0;
    wdata = 0;
    rst_n = 0;
    #1; check_en = 1;
    repeat (3) @(posedge clk);
    @(negedge clk);
    rst_n = 1;
    begin : stim_blk
      integer i;
      // fill without reading
      for (i = 0; i < 24; i = i + 1) begin
        @(negedge clk);
        winc <= 1; rinc <= 0; wdata <= i[7:0];
      end
      // drain without writing
      for (i = 0; i < 24; i = i + 1) begin
        @(negedge clk);
        winc <= 0; rinc <= 1;
      end
      // simultaneous and random traffic
      for (i = 0; i < 1000; i = i + 1) begin
        @(negedge clk);
        winc <= $urandom;
        rinc <= $urandom;
        wdata <= $urandom;
        rst_n <= (($urandom % 200) != 0);
      end
      repeat (20) @(negedge clk);
    end
    $finish;
  end

  initial begin
    #1000000;
    $display("TIMEOUT");
    $finish;
  end

  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule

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
