`timescale 1ns/1ps
module tb;
  reg wclk = 0;
  reg rclk = 0;
  initial begin forever #5 wclk = ~wclk; end
  initial begin forever #17 rclk = ~rclk; end

  reg wrstn, rrstn, winc, rinc;
  reg [7:0] wdata;
  wire wfull_ref, rempty_ref;
  wire [7:0] rdata_ref;
  wire wfull_dut, rempty_dut;
  wire [7:0] rdata_dut;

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
      .wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn),
      .winc(winc), .rinc(rinc), .wdata(wdata),
      .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));

  TopModule #(.WIDTH(8), .DEPTH(16)) dut (
      .wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn),
      .winc(winc), .rinc(rinc), .wdata(wdata),
      .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));

  always @(posedge wclk or posedge rclk or negedge wrstn or negedge rrstn) begin
    #1; check;
  end

  initial begin : stim
    integer i;
    wrstn = 0; rrstn = 0; winc = 0; rinc = 0; wdata = 0;
    #1; check_en = 1;
    repeat (3) @(posedge wclk);
    repeat (3) @(posedge rclk);
    @(negedge wclk); wrstn = 1;
    @(negedge rclk); rrstn = 1;
    repeat (5) @(posedge wclk);

    // Fill the FIFO past full without reading.
    for (i = 0; i < 24; i = i + 1) begin
      @(negedge wclk);
      winc = 1; wdata = i[7:0];
    end
    @(negedge wclk); winc = 0;
    repeat (30) @(posedge rclk);

    // Drain it.
    for (i = 0; i < 24; i = i + 1) begin
      @(negedge rclk);
      rinc = 1;
    end
    @(negedge rclk); rinc = 0;
    repeat (10) @(posedge wclk);

    // Concurrent random traffic on both domains.
    fork
      begin : wr
        integer j;
        for (j = 0; j < 600; j = j + 1) begin
          @(negedge wclk);
          winc = $urandom;
          wdata = $urandom;
        end
        @(negedge wclk); winc = 0;
      end
      begin : rd
        integer k;
        for (k = 0; k < 600; k = k + 1) begin
          @(negedge rclk);
          rinc = $urandom;
        end
        @(negedge rclk); rinc = 0;
      end
    join

    // Independent resets.
    @(negedge wclk); wrstn = 0; winc = 0;
    repeat (4) @(posedge wclk);
    @(negedge wclk); wrstn = 1;
    repeat (5) @(posedge wclk);

    @(negedge rclk); rrstn = 0; rinc = 0;
    repeat (4) @(posedge rclk);
    @(negedge rclk); rrstn = 1;
    repeat (10) @(posedge rclk);

    // Final traffic after the resets.
    fork
      begin : wr2
        integer j;
        for (j = 0; j < 300; j = j + 1) begin
          @(negedge wclk);
          winc = ($urandom % 3) != 0;
          wdata = $urandom;
        end
        @(negedge wclk); winc = 0;
      end
      begin : rd2
        integer k;
        for (k = 0; k < 300; k = k + 1) begin
          @(negedge rclk);
          rinc = ($urandom % 3) != 0;
        end
        @(negedge rclk); rinc = 0;
      end
    join
    repeat (20) @(posedge rclk);
    $finish;
  end

  initial begin
    #5000000;
    $display("TIMEOUT");
    $finish;
  end

  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule

// Provided dual-port RAM used by the submitted TopModule.  Candidates are
// told not to define this module themselves, so the harness supplies it.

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
