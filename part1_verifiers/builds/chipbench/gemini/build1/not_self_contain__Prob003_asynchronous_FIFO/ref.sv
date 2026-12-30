module RefModule #(
    parameter WIDTH = 8,
    parameter DEPTH = 16
) (
    input  logic             wclk,
    input  logic             rclk,
    input  logic             wrstn,
    input  logic             rrstn,
    input  logic             winc,
    input  logic             rinc,
    input  logic [WIDTH-1:0] wdata,
    output logic             wfull,
    output logic             rempty,
    output logic [WIDTH-1:0] rdata
);
    localparam ADDR_W = $clog2(DEPTH);

    logic [ADDR_W:0] waddr_bin;
    logic [ADDR_W:0] raddr_bin;
    logic [ADDR_W:0] waddr_gray;
    logic [ADDR_W:0] raddr_gray;
    logic [ADDR_W:0] wptr_reg;
    logic [ADDR_W:0] rptr_reg;
    logic [ADDR_W:0] wptr_r1, wptr_r2;
    logic [ADDR_W:0] rptr_w1, rptr_w2;

    wire wenc = winc && !wfull;
    wire renc = rinc && !rempty;

    // Write pointer (binary)
    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn)
            waddr_bin <= '0;
        else if (wenc)
            waddr_bin <= waddr_bin + 1'b1;
    end

    // Read pointer (binary)
    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn)
            raddr_bin <= '0;
        else if (renc)
            raddr_bin <= raddr_bin + 1'b1;
    end

    assign waddr_gray = waddr_bin ^ (waddr_bin >> 1);
    assign raddr_gray = raddr_bin ^ (raddr_bin >> 1);

    // Register Gray pointer in source domain (+1 own-clock edge)
    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn)
            wptr_reg <= '0;
        else
            wptr_reg <= waddr_gray;
    end

    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn)
            rptr_reg <= '0;
        else
            rptr_reg <= raddr_gray;
    end

    // 2-FF synchronization into opposite clock domain (+2 other-clock edges)
    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin
            wptr_r1 <= '0;
            wptr_r2 <= '0;
        end else begin
            wptr_r1 <= wptr_reg;
            wptr_r2 <= wptr_r1;
        end
    end

    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            rptr_w1 <= '0;
            rptr_w2 <= '0;
        end else begin
            rptr_w1 <= rptr_reg;
            rptr_w2 <= rptr_w1;
        end
    end

    // Full and empty flags update immediately after the final write/read edge
    assign wfull  = (waddr_gray == {~rptr_w2[ADDR_W:ADDR_W-1], rptr_w2[ADDR_W-2:0]});
    assign rempty = (raddr_gray == wptr_r2);

    dual_port_RAM #(
        .DEPTH (DEPTH),
        .WIDTH (WIDTH)
    ) u_ram (
        .wclk  (wclk),
        .wenc  (wenc),
        .waddr (waddr_bin[ADDR_W-1:0]),
        .wdata (wdata),
        .rclk  (rclk),
        .renc  (renc),
        .raddr (raddr_bin[ADDR_W-1:0]),
        .rdata (rdata)
    );
endmodule
