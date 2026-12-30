`default_nettype wire

module RefModule (
    input        clk,
    input        rst_n,
    input        pass_request,
    output [7:0] clock,
    output       red,
    output       yellow,
    output       green
);
    localparam [1:0] S_IDLE = 2'd0, S_RED = 2'd1, S_YEL = 2'd2, S_GRN = 2'd3;

    reg [1:0] state;
    reg       p_red, p_yel, p_grn;   // light-enable flags (1st register stage)
    reg       r_red, r_yel, r_grn;   // light outputs     (2nd register stage)
    reg [7:0] cnt;

    // state transition evaluated when the countdown equals 3
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= S_IDLE;
            p_red <= 1'b0; p_yel <= 1'b0; p_grn <= 1'b0;
        end else begin
            case (state)
                S_IDLE: begin
                    p_red <= 1'b0; p_yel <= 1'b0; p_grn <= 1'b0;
                    state <= S_RED;
                end
                S_RED: begin
                    p_red <= 1'b1; p_yel <= 1'b0; p_grn <= 1'b0;
                    if (cnt == 8'd3) state <= S_GRN;
                end
                S_YEL: begin
                    p_red <= 1'b0; p_yel <= 1'b1; p_grn <= 1'b0;
                    if (cnt == 8'd3) state <= S_RED;
                end
                default: begin // S_GRN
                    p_red <= 1'b0; p_yel <= 1'b0; p_grn <= 1'b1;
                    if (cnt == 8'd3) state <= S_YEL;
                end
            endcase
        end
    end

    // countdown: shortened by the pedestrian request while green, reloaded when a light turns on
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)                                  cnt <= 8'd10;
        else if (pass_request && r_grn && cnt > 8'd10) cnt <= 8'd10;
        else if (!r_grn && p_grn)                    cnt <= 8'd60;
        else if (!r_yel && p_yel)                    cnt <= 8'd5;
        else if (!r_red && p_red)                    cnt <= 8'd10;
        else                                         cnt <= cnt - 8'd1;
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            r_red <= 1'b0; r_yel <= 1'b0; r_grn <= 1'b0;
        end else begin
            r_red <= p_red; r_yel <= p_yel; r_grn <= p_grn;
        end
    end

    // outputs undefined before the first reset
    reg seen_rst = 1'b0;
    always @(negedge rst_n) seen_rst = 1'b1;
    assign clock  = seen_rst ? cnt   : 8'bx;
    assign red    = seen_rst ? r_red : 1'bx;
    assign yellow = seen_rst ? r_yel : 1'bx;
    assign green  = seen_rst ? r_grn : 1'bx;
endmodule
