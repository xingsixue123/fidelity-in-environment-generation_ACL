`timescale 1ns/1ps
module tb;
  reg wclk=0;
  reg rclk=0;
  reg wrstn=0;
  reg rrstn=0;
  reg winc=0;
  reg rinc=0;
  reg [7:0] wdata=0;
  wire wfull_ref;
  wire wfull_dut;
  wire rempty_ref;
  wire rempty_dut;
  wire [7:0] rdata_ref;
  wire [7:0] rdata_dut;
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
  always @(negedge wrstn or negedge rrstn) begin #1; check; end
  RefModule ref_inst(.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_ref), .rempty(rempty_ref), .rdata(rdata_ref));
  TopModule dut_inst(.wclk(wclk), .rclk(rclk), .wrstn(wrstn), .rrstn(rrstn), .winc(winc), .rinc(rinc), .wdata(wdata), .wfull(wfull_dut), .rempty(rempty_dut), .rdata(rdata_dut));

  always #5 wclk = ~wclk;
  always #7 rclk = ~rclk;
  task check;
    begin
      samples=samples+1;
      if (!same(wfull_ref, wfull_dut, 1) ||
          !same(rempty_ref, rempty_dut, 1) ||
          !same(rdata_ref, rdata_dut, 8)) begin
        errors=errors+1;
        if(errors<=8) $display("Mismatch at %0t", $time);
      end
      
    end
  endtask
  always @(posedge wclk or negedge wclk or posedge rclk or negedge rclk) begin #1; check; end

  task tick; begin @(negedge wclk); #2; end endtask

  initial begin


// All stimulus changes on even times; both positive clock edges are at odd times.
wrstn=1; rrstn=1; #2; wrstn=0; rrstn=0; #32; wrstn=1; rrstn=1;
tick; winc=1;
repeat(28) begin tick; wdata=rng(); end
winc=0; repeat(8) tick; rinc=1; repeat(42) tick; rinc=0;
for(i=0;i<12;i=i+1) begin
 tick; winc=1; rinc=0;
 repeat(25) begin tick; wdata=rng(); end
 winc=0; repeat(8) tick; rinc=1; repeat(40) tick; rinc=0;
end
repeat(3200) begin tick; winc=(rng()%3)!=0; rinc=(rng()%3)!=0; wdata=rng(); end
winc=0; rinc=0; repeat(3) tick;
wrstn=0; rrstn=0; repeat(3) tick; wrstn=1; rrstn=1; repeat(5) tick;
winc=1; repeat(24) begin tick; wdata=rng(); end
winc=0; repeat(8) tick; rinc=1; repeat(42) tick; rinc=0;

    #12; $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
