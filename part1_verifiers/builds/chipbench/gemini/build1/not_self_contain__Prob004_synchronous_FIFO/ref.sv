module RefModule #(
    parameter WIDTH = 8,
    parameter DEPTH = 16
) (
    input  logic             clk,
    input  logic             rst_n,
    input  logic             winc,
    input  logic             rinc,
    input  logic [WIDTH-1:0] wdata,
    output logic             wfull,
    output logic             rempty,
    output logic [WIDTH-1:0] rdata
);
    localparam ADDR_W = $clog2(DEPTH);

    logic [ADDR_W:0] wptr;
    logic [ADDR_W:0] rptr;

    wire wenc = winc && !wfull;
    wire renc = rinc && !rempty;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            wptr <= '0;
        else if (wenc)
            wptr <= wptr + 1'b1;
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            rptr <= '0;
        else if (renc)
            rptr <= rptr + 1'b1;
    end

    assign wfull  = (wptr[ADDR_W] != rptr[ADDR_W]) && (wptr[ADDR_W-1:0] == rptr[ADDR_W-1:0]);
    assign rempty = (wptr == rptr);

    dual_port_RAM #(
        .DEPTH (DEPTH),
        .WIDTH (WIDTH)
    ) u_ram (
        .wclk  (clk),
        .wenc  (wenc),
        .waddr (wptr[ADDR_W-1:0]),
        .wdata (wdata),
        .rclk  (clk),
        .renc  (renc),
        .raddr (rptr[ADDR_W-1:0]),
        .rdata (rdata)
    );
endmodule
