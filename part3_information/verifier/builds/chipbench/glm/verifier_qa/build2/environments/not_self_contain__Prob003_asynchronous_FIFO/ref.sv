module RefModule #(
    parameter WIDTH = 8,
    parameter DEPTH = 16
) (
    input wclk, input rclk, input wrstn, input rrstn, input winc, input rinc,
    input [WIDTH-1:0] wdata, output wfull, output rempty, output [WIDTH-1:0] rdata
);
localparam ADDR = $clog2(DEPTH);
localparam PTRW = ADDR + 1;
reg [PTRW-1:0] wbin = 0;
reg [PTRW-1:0] rbin = 0;
reg [PTRW-1:0] wgray = 0;
reg [PTRW-1:0] rgray = 0;
reg [PTRW-1:0] rgray_w1 = 0;
reg [PTRW-1:0] rgray_w2 = 0;
reg [PTRW-1:0] wgray_r1 = 0;
reg [PTRW-1:0] wgray_r2 = 0;

function [PTRW-1:0] bin2gray(input [PTRW-1:0] value);
    bin2gray = value ^ (value >> 1);
endfunction

function [PTRW-1:0] gray2bin(input [PTRW-1:0] gray);
    reg [PTRW:0] value;
    integer i;
    begin
        value[PTRW] = 1'b0;
        for (i = PTRW-1; i >= 0; i = i - 1) value[i] = value[i+1] ^ gray[i];
        gray2bin = value[PTRW-1:0];
    end
endfunction

wire [PTRW-1:0] rbin_for_w = gray2bin(rgray_w2);
wire [PTRW-1:0] wbin_for_r = gray2bin(wgray_r2);
assign wfull = ((wbin - rbin_for_w) == DEPTH);
assign rempty = (rbin == wbin_for_r);

dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) ram_i (
    .wclk(wclk), .wenc(winc && !wfull), .waddr(wbin[ADDR-1:0]), .wdata(wdata),
    .rclk(rclk), .renc(rinc && !rempty), .raddr(rbin[ADDR-1:0]), .rdata(rdata)
);

always @(posedge wclk or negedge wrstn) begin
    if (!wrstn) begin
        wbin <= 0; wgray <= 0; rgray_w1 <= 0; rgray_w2 <= 0;
    end else begin
        wgray <= bin2gray(wbin);
        rgray_w1 <= rgray;
        rgray_w2 <= rgray_w1;
        if (winc && !wfull) wbin <= wbin + 1'b1;
    end
end

always @(posedge rclk or negedge rrstn) begin
    if (!rrstn) begin
        rbin <= 0; rgray <= 0; wgray_r1 <= 0; wgray_r2 <= 0;
    end else begin
        rgray <= bin2gray(rbin);
        wgray_r1 <= wgray;
        wgray_r2 <= wgray_r1;
        if (rinc && !rempty) rbin <= rbin + 1'b1;
    end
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
