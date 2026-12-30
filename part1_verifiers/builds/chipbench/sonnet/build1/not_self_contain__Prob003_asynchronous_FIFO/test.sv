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

`timescale 1ns/1ps
module tb;
  reg wclk = 1'b0, rclk = 1'b0;
  real whp = 5.0, rhp = 6.8;
  // all wclk edges are at multiples of 0.1 ns, all rclk edges at 0.05 ns + multiples of 0.1 ns: the two clocks never switch simultaneously
  always #(whp) wclk = ~wclk;
  initial begin #0.05; forever #(rhp) rclk = ~rclk; end
  reg wrstn = 1'b0, rrstn = 1'b0;
  reg winc = 1'b0, rinc = 1'b0;
  reg [7:0] wdata = 8'd0;
  wire wfull_r, rempty_r, wfull_e, rempty_e, wfull_l, rempty_l, wfull_d, rempty_d;
  wire [7:0] rdata_r, rdata_e, rdata_l, rdata_d;
  // reference model (spec timing)
  RefModule ref0 (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata),
                  .wfull(wfull_r), .rempty(rempty_r), .rdata(rdata_r));
  // fastest / slowest flag behaviour that still honours the spec: used as tolerance band for the flags
  Ref_afifo #(.GRAYREG(0), .FLAGREG(0)) m_early (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata),
                  .wfull(wfull_e), .rempty(rempty_e), .rdata(rdata_e));
  Ref_afifo #(.GRAYREG(1), .FLAGREG(1)) m_late (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata),
                  .wfull(wfull_l), .rempty(rempty_l), .rdata(rdata_l));
  TopModule dut (.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata),
                  .wfull(wfull_d), .rempty(rempty_d), .rdata(rdata_d));

  integer errors = 0, samples = 0;
  reg chk_en = 1'b0;
  reg rd_valid = 1'b0;
  always @(posedge rclk or negedge rrstn) begin
    if (!rrstn) rd_valid <= 1'b0;
    else if (rinc && !rempty_r) rd_valid <= 1'b1;
  end
  reg [7:0] rm, dm;
  task do_check;
    reg bad;
    begin
      if (chk_en) begin
        samples = samples + 1;
        bad = 1'b0;
        if ((wfull_e === 1'b0 || wfull_e === 1'b1) && wfull_e === wfull_l && wfull_d !== wfull_e) bad = 1'b1;
        if ((rempty_e === 1'b0 || rempty_e === 1'b1) && rempty_e === rempty_l && rempty_d !== rempty_e) bad = 1'b1;
        if (rd_valid && rrstn) begin
          rm = rdata_r; dm = rdata_d;
          if (rm !== (rm ^ dm ^ rm)) bad = 1'b1;
        end
        if (bad) begin
          errors = errors + 1;
          if (errors <= 8) $display("MISMATCH t=%0t wfull e/l/d=%b/%b/%b rempty e/l/d=%b/%b/%b rdata ref/dut=%h/%h", $time, wfull_e, wfull_l, wfull_d, rempty_e, rempty_l, rempty_d, rdata_r, rdata_d);
        end
      end
    end
  endtask
  always @(wclk) begin #0.4; do_check; end
  always @(rclk) begin #0.4; do_check; end

  // stimulus: write side
  integer pw = 50, pr = 50;
  reg in_reset = 1'b1;
  initial begin : wside
    forever begin
      @(posedge wclk); #2;
      if (in_reset) begin
        winc = $urandom; wdata = $urandom;
      end else begin
        wdata = $urandom;
        if (wfull_e === wfull_l) winc = (($urandom % 100) < pw); else winc = 1'b0;
      end
    end
  end
  initial begin : rside
    forever begin
      @(posedge rclk); #2.1;
      if (in_reset) begin
        rinc = $urandom;
      end else begin
        if (rempty_e === rempty_l) rinc = (($urandom % 100) < pr); else rinc = 1'b0;
      end
    end
  end
  // controller
  integer k, r;
  initial begin : ctl
    #47.3;
    wrstn = 1'b1; rrstn = 1'b1; in_reset = 1'b0; chk_en = 1'b1;
    for (k = 0; k < 90; k = k + 1) begin
      case ($urandom % 9)
        0: begin pw = 100; pr = 0;   end
        1: begin pw = 0;   pr = 100; end
        2: begin pw = 100; pr = 100; end
        3: begin pw = 50;  pr = 50;  end
        4: begin pw = 90;  pr = 20;  end
        5: begin pw = 20;  pr = 90;  end
        6: begin pw = 70;  pr = 70;  end
        7: begin pw = 100; pr = 8;   end
        default: begin pw = 8; pr = 100; end
      endcase
      case ($urandom % 4)
        0: begin whp = 5.0;  rhp = 6.8; end
        1: begin whp = 3.9;  rhp = 7.3; end
        2: begin whp = 7.3;  rhp = 3.9; end
        default: begin whp = 5.5; rhp = 5.2; end
      endcase
      #(150 + ($urandom % 900));
      if (($urandom % 4) == 0) begin
        // simultaneous asynchronous reset of both domains, asserted and released away from clock edges
        @(posedge wclk); #3.317; in_reset = 1'b1; wrstn = 1'b0; rrstn = 1'b0;
        #(70 + ($urandom % 60));
        @(posedge wclk); #2.137; wrstn = 1'b1; rrstn = 1'b1; in_reset = 1'b0;
      end
    end
    // final: drain and settle
    pw = 0; pr = 100; whp = 5.0; rhp = 6.8; #1500;
    pw = 100; pr = 0; #1000;
    pw = 0; pr = 100; #1500;
    $finish;
  end
  final begin
    $display("Simulation finished at %0t ns", $time);
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
