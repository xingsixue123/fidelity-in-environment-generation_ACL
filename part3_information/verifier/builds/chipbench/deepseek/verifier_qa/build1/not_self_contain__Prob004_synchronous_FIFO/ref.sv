module RefModule #(
    parameter WIDTH = 8,
    parameter DEPTH = 16
) (
    input clk,
    input rst_n,
    input winc,
    input rinc,
    input [WIDTH-1:0] wdata,
    output reg wfull,
    output reg rempty,
    output [WIDTH-1:0] rdata
);
    localparam ADDR = $clog2(DEPTH);
    reg [ADDR:0] wbin, rbin;
    wire wenc = winc && !wfull;
    wire renc = rinc && !rempty;
    wire [ADDR:0] wbin_next = wbin + (wenc ? 1'b1 : 1'b0);
    wire [ADDR:0] rbin_next = rbin + (renc ? 1'b1 : 1'b0);
    wire wfull_next = (wbin_next[ADDR] != rbin_next[ADDR]) &&
                      (wbin_next[ADDR-1:0] == rbin_next[ADDR-1:0]);
    wire rempty_next = (wbin_next == rbin_next);

    dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) ram (
        .wclk(clk), .wenc(wenc), .waddr(wbin[ADDR-1:0]), .wdata(wdata),
        .rclk(clk), .renc(renc), .raddr(rbin[ADDR-1:0]), .rdata(rdata)
    );

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wbin <= 0; rbin <= 0; wfull <= 1'b0; rempty <= 1'b1;
        end else begin
            wbin <= wbin_next;
            rbin <= rbin_next;
            wfull <= wfull_next;
            rempty <= rempty_next;
        end
    end
endmodule
