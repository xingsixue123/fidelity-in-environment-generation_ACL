`timescale 1ns/1ps
`default_nettype wire

// private copy of the provided dual-port RAM (name prefixed so it never clashes with the environment's / candidate's names)
module Ref_dual_port_RAM #(parameter DEPTH = 16, parameter WIDTH = 8)(
    input                        wclk,
    input                        wenc,
    input  [$clog2(DEPTH)-1:0]   waddr,
    input  [WIDTH-1:0]           wdata,
    input                        rclk,
    input                        renc,
    input  [$clog2(DEPTH)-1:0]   raddr,
    output reg [WIDTH-1:0]       rdata
);
    reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
    always @(posedge wclk) if (wenc) RAM_MEM[waddr] <= wdata;
    always @(posedge rclk) if (renc) rdata <= RAM_MEM[raddr];
endmodule

// Synchronous FIFO (single clock).  Pointers carry one extra wrap bit.
//  - write accepted at a rising edge iff winc && !wfull (pre-edge flag); read accepted iff rinc && !rempty (pre-edge flag)
//  - wfull / rempty always describe the CURRENT fill level (they change right after the edge that fills/empties the FIFO)
//  - rdata comes from the RAM output register: it is loaded at the edge of an accepted read and holds otherwise
//  - rst_n active low resets the pointers (FIFO empty).  rdata is not defined between a reset and the first accepted read (X here => not compared).
module RefModule #(
    parameter WIDTH = 8,
    parameter DEPTH = 16
)(
    input              clk,
    input              rst_n,
    input              winc,
    input              rinc,
    input  [WIDTH-1:0] wdata,
    output             wfull,
    output             rempty,
    output [WIDTH-1:0] rdata
);
    localparam AW = $clog2(DEPTH);

    reg  [AW:0] wptr, rptr;
    reg         rd_valid;
    wire [WIDTH-1:0] ram_rdata;

    assign rempty = (wptr == rptr);
    assign wfull  = (wptr[AW] != rptr[AW]) && (wptr[AW-1:0] == rptr[AW-1:0]);

    wire wenc = winc & ~wfull;
    wire renc = rinc & ~rempty;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wptr     <= {(AW+1){1'b0}};
            rptr     <= {(AW+1){1'b0}};
            rd_valid <= 1'b0;
        end else begin
            if (wenc) wptr <= wptr + 1'b1;
            if (renc) begin
                rptr     <= rptr + 1'b1;
                rd_valid <= 1'b1;
            end
        end
    end

    Ref_dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) u_ram (
        .wclk(clk), .wenc(wenc), .waddr(wptr[AW-1:0]), .wdata(wdata),
        .rclk(clk), .renc(renc), .raddr(rptr[AW-1:0]), .rdata(ram_rdata)
    );

    assign rdata = rd_valid ? ram_rdata : {WIDTH{1'bx}};
endmodule
