`timescale 1 ps/1 ps

module stimulus_gen (
    input  wclk,
    input  rclk,
    output logic wrstn,
    output logic rrstn,
    output logic winc,
    output logic rinc,
    output logic [7:0] wdata,
    input wire wfull,
    input wire rempty,
    input wire [7:0] rdata
);
    initial begin
        wrstn <= 0; rrstn <= 0; winc <= 0; rinc <= 0; wdata <= 0;
        repeat (3) @(posedge wclk); repeat (3) @(posedge rclk); #1 wrstn <= 1; #10 rrstn <= 1;
        repeat (2500) begin
            @(posedge wclk); winc <= (($urandom & 3) != 0) && !wfull; wdata <= $urandom;
            @(posedge rclk); rinc <= (($urandom & 3) != 0) && !rempty;
        end
        #1;
    end
endmodule

module tb;
    reg wclk = 0;
    reg rclk = 0;
    initial forever #4 wclk = ~wclk;
    initial forever #7 rclk = ~rclk;
     logic wrstn;
     logic rrstn;
     logic winc;
     logic rinc;
     logic [7:0] wdata;
     wire wfull_ref;
     wire wfull_dut;
     wire rempty_ref;
     wire rempty_dut;
     wire [7:0] rdata_ref;
     wire [7:0] rdata_dut;
    integer clocks = 0;
    integer errors = 0;
    wire tb_match = 1'b1 && (wfull_ref === wfull_dut) && (rempty_ref === rempty_dut) && (rdata_ref === rdata_dut);
    stimulus_gen stim1 (
        .wclk(wclk),
        .rclk(rclk),
        .wrstn(wrstn),
        .rrstn(rrstn),
        .winc(winc),
        .rinc(rinc),
        .wdata(wdata)
    );

    RefModule good1 (
        .wclk(wclk),
        .rclk(rclk),
        .wrstn(wrstn),
        .rrstn(rrstn),
        .winc(winc),
        .rinc(rinc),
        .wdata(wdata),
        .wfull(wfull_ref),
        .rempty(rempty_ref),
        .rdata(rdata_ref)
    );

    TopModule top_module1 (
        .wclk(wclk),
        .rclk(rclk),
        .wrstn(wrstn),
        .rrstn(rrstn),
        .winc(winc),
        .rinc(rinc),
        .wdata(wdata),
        .wfull(wfull_dut),
        .rempty(rempty_dut),
        .rdata(rdata_dut)
    );

    always @(posedge wclk, negedge wclk or posedge rclk, negedge rclk) begin
        clocks = clocks + 1;
        if (!tb_match) errors = errors + 1;
    end
    final begin
        if (errors != 0) $display("Hint: first/total mismatches reflected below.");
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, clocks);
    end

    initial begin
        #1200000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
module dual_port_RAM #(parameter DEPTH = 16, parameter WIDTH = 8)(
    input wclk, input wenc, input [$clog2(DEPTH)-1:0] waddr, input [WIDTH-1:0] wdata,
    input rclk, input renc, input [$clog2(DEPTH)-1:0] raddr, output reg [WIDTH-1:0] rdata
);
reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
always @(posedge wclk) if (wenc) RAM_MEM[waddr] <= wdata;
always @(posedge rclk) if (renc) rdata <= RAM_MEM[raddr];
endmodule
