module RefModule #(
    parameter WIDTH = 8,
    parameter DEPTH = 16
) (
    input clk, input rst_n, input winc, input rinc, input [WIDTH-1:0] wdata,
    output wfull, output rempty, output [WIDTH-1:0] rdata
);
localparam ADDR = $clog2(DEPTH);
reg [ADDR-1:0] wptr = 0;
reg [ADDR-1:0] rptr = 0;
wire do_write = winc && !wfull;
wire do_read = rinc && !rempty;
dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) ram_i (
    .wclk(clk), .wenc(do_write), .waddr(wptr), .wdata(wdata),
    .rclk(clk), .renc(do_read), .raddr(rptr), .rdata(rdata)
);
assign wfull = ((wptr - rptr) == DEPTH[ADDR-1:0]);
assign rempty = (wptr == rptr);
always @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
        wptr <= 0; rptr <= 0;
    end else begin
        if (do_write) wptr <= wptr + 1'b1;
        if (do_read) rptr <= rptr + 1'b1;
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
