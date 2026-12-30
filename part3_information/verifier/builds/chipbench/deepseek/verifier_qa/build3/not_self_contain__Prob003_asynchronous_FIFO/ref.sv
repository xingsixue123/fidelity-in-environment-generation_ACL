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
    input wclk,
    input rclk,
    input wrstn,
    input rrstn,
    input winc,
    input rinc,
    input [WIDTH-1:0] wdata,
    output reg wfull,
    output reg rempty,
    output [WIDTH-1:0] rdata
);
    localparam ASIZE = $clog2(DEPTH);
    localparam PS = ASIZE + 1;

    reg [PS-1:0] wbin, wgray;
    reg [PS-1:0] rbin, rgray;
    reg [PS-1:0] wq1_rptr, wq2_rptr;
    reg [PS-1:0] rq1_wgray, rq2_wgray;

    wire [PS-1:0] wbin_next = wbin + ((winc && !wfull) ? 1'b1 : 1'b0);
    wire [PS-1:0] rbin_next = rbin + ((rinc && !rempty) ? 1'b1 : 1'b0);
    wire [PS-1:0] wgray_next = (wbin_next >> 1) ^ wbin_next;
    wire [PS-1:0] rgray_next = (rbin_next >> 1) ^ rbin_next;
    wire [PS-1:0] rptr_full = {~wq2_rptr[PS-1:PS-2], wq2_rptr[PS-3:0]};

    wire wfull_next = (wgray_next == rptr_full);
    wire rempty_next = (rgray_next == rq2_wgray);
    wire wr_en = winc && !wfull;
    wire rd_en = rinc && !rempty;

    dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) ram(
        .wclk(wclk), .wenc(wr_en), .waddr(wbin[ASIZE-1:0]), .wdata(wdata),
        .rclk(rclk), .renc(rd_en), .raddr(rbin[ASIZE-1:0]), .rdata(rdata));

    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            wbin <= {PS{1'b0}};
            wgray <= {PS{1'b0}};
            wq1_rptr <= {PS{1'b0}};
            wq2_rptr <= {PS{1'b0}};
            wfull <= 1'b0;
        end else begin
            wbin <= wbin_next;
            wgray <= (wbin >> 1) ^ wbin;
            wq1_rptr <= rgray;
            wq2_rptr <= wq1_rptr;
            wfull <= wfull_next;
        end
    end

    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin
            rbin <= {PS{1'b0}};
            rgray <= {PS{1'b0}};
            rq1_wgray <= {PS{1'b0}};
            rq2_wgray <= {PS{1'b0}};
            rempty <= 1'b1;
        end else begin
            rbin <= rbin_next;
            rgray <= (rbin >> 1) ^ rbin;
            rq1_wgray <= wgray;
            rq2_wgray <= rq1_wgray;
            rempty <= rempty_next;
        end
    end
endmodule
