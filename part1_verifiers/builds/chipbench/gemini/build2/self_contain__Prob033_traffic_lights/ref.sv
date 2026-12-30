module RefModule (
    input            clk,
    input            rst_n,
    input            pass_request,
    output reg [7:0] clock,
    output reg       red,
    output reg       yellow,
    output reg       green
);

    localparam [1:0] S_IDLE = 2'd0;
    localparam [1:0] S_RED  = 2'd1;
    localparam [1:0] S_YEL  = 2'd2;
    localparam [1:0] S_GRN  = 2'd3;

    reg [1:0] state;
    reg       p_red, p_yellow, p_green;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state    <= S_IDLE;
            p_red    <= 1'b0;
            p_yellow <= 1'b0;
            p_green  <= 1'b0;
        end else begin
            case (state)
                S_IDLE: begin
                    p_red    <= 1'b0;
                    p_yellow <= 1'b0;
                    p_green  <= 1'b0;
                    state    <= S_RED;
                end
                S_RED: begin
                    p_red    <= 1'b1;
                    p_yellow <= 1'b0;
                    p_green  <= 1'b0;
                    if (clock == 8'd3)
                        state <= S_GRN;
                end
                S_GRN: begin
                    p_red    <= 1'b0;
                    p_yellow <= 1'b0;
                    p_green  <= 1'b1;
                    if (clock == 8'd3)
                        state <= S_YEL;
                end
                S_YEL: begin
                    p_red    <= 1'b0;
                    p_yellow <= 1'b1;
                    p_green  <= 1'b0;
                    if (clock == 8'd3)
                        state <= S_RED;
                end
                default: state <= S_IDLE;
            endcase
        end
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            red    <= 1'b0;
            yellow <= 1'b0;
            green  <= 1'b0;
        end else begin
            red    <= p_red;
            yellow <= p_yellow;
            green  <= p_green;
        end
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            clock <= 8'd10;
        end else if (pass_request && green && (clock > 8'd10)) begin
            clock <= 8'd10;
        end else if (!green && p_green) begin
            clock <= 8'd60;
        end else if (!yellow && p_yellow) begin
            clock <= 8'd5;
        end else if (!red && p_red) begin
            clock <= 8'd10;
        end else begin
            clock <= clock - 8'd1;
        end
    end

endmodule
