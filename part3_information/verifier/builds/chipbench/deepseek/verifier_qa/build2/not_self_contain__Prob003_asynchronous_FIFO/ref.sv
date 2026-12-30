module RefModule #(
    parameter WIDTH = 8,
    parameter DEPTH = 16
) (
    input  wire             wclk,
    input  wire             rclk,
    input  wire             wrstn,
    input  wire             rrstn,
    input  wire             winc,
    input  wire             rinc,
    input  wire [WIDTH-1:0] wdata,
    output reg              wfull,
    output reg              rempty,
    output wire [WIDTH-1:0] rdata
);
    localparam ADDRSIZE = $clog2(DEPTH);
    localparam PTRSIZE  = ADDRSIZE + 1;

    reg [PTRSIZE-1:0] wbin, wgray;
    reg [PTRSIZE-1:0] rbin, rgray;
    reg [PTRSIZE-1:0] wq1_rgray, wq2_rgray;
    reg [PTRSIZE-1:0] rq1_wgray, rq2_wgray;

    function [PTRSIZE-1:0] bin2gray;
        input [PTRSIZE-1:0] b;
        begin
            bin2gray = (b >> 1) ^ b;
        end
    endfunction

    wire accept_w = winc && !wfull;
    wire accept_r = rinc && !rempty;
    wire [PTRSIZE-1:0] wbin_next = wbin + {{(PTRSIZE-1){1'b0}}, accept_w};
    wire [PTRSIZE-1:0] rbin_next = rbin + {{(PTRSIZE-1){1'b0}}, accept_r};
    wire [PTRSIZE-1:0] wgray_next = bin2gray(wbin_next);
    wire [PTRSIZE-1:0] rgray_next = bin2gray(rbin_next);
    wire wfull_next = (wgray_next == {~wq2_rgray[PTRSIZE-1:PTRSIZE-2], wq2_rgray[PTRSIZE-3:0]});
    wire rempty_next = (rgray_next == rq2_wgray);

    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            wbin <= {PTRSIZE{1'b0}};
            wgray <= {PTRSIZE{1'b0}};
            wfull <= 1'b0;
            wq1_rgray <= {PTRSIZE{1'b0}};
            wq2_rgray <= {PTRSIZE{1'b0}};
        end else begin
            wbin <= wbin_next;
            wgray <= bin2gray(wbin);
            wfull <= wfull_next;
            wq1_rgray <= rgray;
            wq2_rgray <= wq1_rgray;
        end
    end

    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin
            rbin <= {PTRSIZE{1'b0}};
            rgray <= {PTRSIZE{1'b0}};
            rempty <= 1'b1;
            rq1_wgray <= {PTRSIZE{1'b0}};
            rq2_wgray <= {PTRSIZE{1'b0}};
        end else begin
            rbin <= rbin_next;
            rgray <= bin2gray(rbin);
            rempty <= rempty_next;
            rq1_wgray <= wgray;
            rq2_wgray <= rq1_wgray;
        end
    end

    dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) u_ram (
        .wclk(wclk),
        .wenc(accept_w),
        .waddr(wbin[ADDRSIZE-1:0]),
        .wdata(wdata),
        .rclk(rclk),
        .renc(accept_r),
        .raddr(rbin[ADDRSIZE-1:0]),
        .rdata(rdata)
    );
endmodule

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
