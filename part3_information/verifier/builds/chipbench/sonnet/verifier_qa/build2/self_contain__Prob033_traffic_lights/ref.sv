module RefModule (
    input        clk,
    input        rst_n,
    input        pass_request,
    output reg [7:0] clock,
    output reg red,
    output reg yellow,
    output reg green
);
    localparam [1:0] idle = 2'd0, s_red = 2'd1, s_yellow = 2'd2, s_green = 2'd3;
    reg [1:0] state;
    reg p_red, p_yellow, p_green;

    // countdown counter (drives the clock output)
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) clock <= 8'd10;
        else if (!green  && p_green)  clock <= 8'd60;      // light change: reload
        else if (!yellow && p_yellow) clock <= 8'd5;
        else if (!red    && p_red)    clock <= 8'd10;
        else if (pass_request && green && clock > 8'd10)   // pedestrian request: remaining green > 10 -> 10
                                      clock <= 8'd10;
        else                          clock <= clock - 8'd1;
    end

    // state machine: transition evaluated at clock == 3
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= idle;
            p_red <= 1'b0; p_yellow <= 1'b0; p_green <= 1'b0;
        end else begin
            case (state)
                idle: begin
                    p_red <= 1'b0; p_yellow <= 1'b0; p_green <= 1'b0;
                    state <= s_red;
                end
                s_red: begin
                    p_red <= 1'b1; p_yellow <= 1'b0; p_green <= 1'b0;
                    if (clock == 8'd3) state <= s_green;
                end
                s_yellow: begin
                    p_red <= 1'b0; p_yellow <= 1'b1; p_green <= 1'b0;
                    if (clock == 8'd3) state <= s_red;
                end
                s_green: begin
                    p_red <= 1'b0; p_yellow <= 1'b0; p_green <= 1'b1;
                    if (clock == 8'd3) state <= s_yellow;
                end
            endcase
        end
    end

    // registered light outputs
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            red <= 1'b0; yellow <= 1'b0; green <= 1'b0;
        end else begin
            red    <= p_red;
            yellow <= p_yellow;
            green  <= p_green;
        end
    end
endmodule
