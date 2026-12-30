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
    output wire             wfull,
    output wire             rempty,
    output wire [WIDTH-1:0] rdata
);
    localparam ADDR_W = $clog2(DEPTH);

    reg  [ADDR_W:0] waddr_bin;
    wire [ADDR_W:0] waddr_gray_comb;
    reg  [ADDR_W:0] waddr_gray_reg;
    reg  [ADDR_W:0] rptr_w1;
    reg  [ADDR_W:0] rptr_w2;

    reg  [ADDR_W:0] raddr_bin;
    wire [ADDR_W:0] raddr_gray_comb;
    reg  [ADDR_W:0] raddr_gray_reg;
    reg  [ADDR_W:0] wptr_r1;
    reg  [ADDR_W:0] wptr_r2;

    wire wen = winc && !wfull;
    wire ren = rinc && !rempty;

    // Write domain
    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn)
            waddr_bin <= {(ADDR_W+1){1'b0}};
        else if (wen)
            waddr_bin <= waddr_bin + {{ADDR_W{1'b0}}, 1'b1};
    end

    assign waddr_gray_comb = waddr_bin ^ (waddr_bin >> 1);

    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn)
            waddr_gray_reg <= {(ADDR_W+1){1'b0}};
        else
            waddr_gray_reg <= waddr_gray_comb;
    end

    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            rptr_w1 <= {(ADDR_W+1){1'b0}};
            rptr_w2 <= {(ADDR_W+1){1'b0}};
        end else begin
            rptr_w1 <= raddr_gray_reg;
            rptr_w2 <= rptr_w1;
        end
    end

    assign wfull = (waddr_gray_comb == {~rptr_w2[ADDR_W:ADDR_W-1], rptr_w2[ADDR_W-2:0]});

    // Read domain
    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn)
            raddr_bin <= {(ADDR_W+1){1'b0}};
        else if (ren)
            raddr_bin <= raddr_bin + {{ADDR_W{1'b0}}, 1'b1};
    end

    assign raddr_gray_comb = raddr_bin ^ (raddr_bin >> 1);

    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn)
            raddr_gray_reg <= {(ADDR_W+1){1'b0}};
        else
            raddr_gray_reg <= raddr_gray_comb;
    end

    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin
            wptr_r1 <= {(ADDR_W+1){1'b0}};
            wptr_r2 <= {(ADDR_W+1){1'b0}};
        end else begin
            wptr_r1 <= waddr_gray_reg;
            wptr_r2 <= wptr_r1;
        end
    end

    assign rempty = (raddr_gray_comb == wptr_r2);

    dual_port_RAM #(
        .DEPTH(DEPTH),
        .WIDTH(WIDTH)
    ) u_ram (
        .wclk  (wclk),
        .wenc  (wen),
        .waddr (waddr_bin[ADDR_W-1:0]),
        .wdata (wdata),
        .rclk  (rclk),
        .renc  (ren),
        .raddr (raddr_bin[ADDR_W-1:0]),
        .rdata (rdata)
    );
endmodule
