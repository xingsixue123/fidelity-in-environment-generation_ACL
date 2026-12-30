`timescale 1ns/1ps

module dual_port_RAM #(parameter DEPTH = 16, parameter WIDTH = 8)(
    input wclk,
    input wenc,
    input [$clog2(DEPTH)-1:0] waddr,
    input [WIDTH-1:0] wdata,
    input rclk,
    input renc,
    input [$clog2(DEPTH)-1:0] raddr,
    output reg [WIDTH-1:0] rdata
);
    reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];
    always @(posedge wclk) begin
        if (wenc) RAM_MEM[waddr] <= wdata;
    end
    always @(posedge rclk) begin
        if (renc) rdata <= RAM_MEM[raddr];
    end
endmodule

module RefModule #(parameter WIDTH = 8, parameter DEPTH = 16)(
    input clk,
    input rst_n,
    input winc,
    input rinc,
    input [WIDTH-1:0] wdata,
    output reg wfull,
    output reg rempty,
    output [WIDTH-1:0] rdata
);
    localparam ASIZE = $clog2(DEPTH);
    localparam PS = ASIZE + 1;

    reg [PS-1:0] wbin, rbin;
    wire wr_en = winc && !wfull;
    wire rd_en = rinc && !rempty;
    wire [PS-1:0] wbin_next = wbin + (wr_en ? 1'b1 : 1'b0);
    wire [PS-1:0] rbin_next = rbin + (rd_en ? 1'b1 : 1'b0);
    wire wfull_next = (wbin_next[ASIZE] != rbin[ASIZE]) &&
                      (wbin_next[ASIZE-1:0] == rbin[ASIZE-1:0]);
    wire rempty_next = (rbin_next == wbin);

    dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) ram(
        .wclk(clk), .wenc(wr_en), .waddr(wbin[ASIZE-1:0]), .wdata(wdata),
        .rclk(clk), .renc(rd_en), .raddr(rbin[ASIZE-1:0]), .rdata(rdata));

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wbin <= {PS{1'b0}};
            rbin <= {PS{1'b0}};
            wfull <= 1'b0;
            rempty <= 1'b1;
        end else begin
            wbin <= wbin_next;
            rbin <= rbin_next;
            wfull <= wfull_next;
            rempty <= rempty_next;
        end
    end
endmodule
