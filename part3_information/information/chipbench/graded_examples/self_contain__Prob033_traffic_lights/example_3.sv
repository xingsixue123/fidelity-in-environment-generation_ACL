module TopModule(
    input            clk,
    input            rst_n,
    input            pass_request,
    output reg [7:0] clock,
    output reg       red,
    output reg       yellow,
    output reg       green
);
    localparam [1:0] INIT = 2'd0, RED = 2'd1, GREEN = 2'd2, YELLOW = 2'd3;

    reg [1:0] st;
    reg [1:0] init_cnt;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            clock    <= 8'd10;
            red      <= 1'b0;
            yellow   <= 1'b0;
            green    <= 1'b0;
            st       <= INIT;
            init_cnt <= 2'd0;
        end
        else begin
            case (st)
                INIT: begin
                    // lights stay off for two edges (clock 9, 8); third edge turns red on with clock 10
                    if (init_cnt == 2'd0) begin
                        clock    <= 8'd9;
                        init_cnt <= 2'd1;
                    end
                    else if (init_cnt == 2'd1) begin
                        clock    <= 8'd8;
                        init_cnt <= 2'd2;
                    end
                    else begin
                        red   <= 1'b1;
                        clock <= 8'd10;
                        st    <= RED;
                    end
                end
                RED: begin
                    if (clock == 8'd1) begin
                        red    <= 1'b0;
                        green  <= 1'b1;
                        clock  <= 8'd60;
                        st     <= GREEN;
                    end
                    else
                        clock <= clock - 8'd1;
                end
                GREEN: begin
                    if (clock == 8'd1) begin
                        green  <= 1'b0;
                        yellow <= 1'b1;
                        clock  <= 8'd5;
                        st     <= YELLOW;
                    end
                    else if (pass_request && clock > 8'd10)
                        clock <= 8'd10;          // pedestrian request shortens green to 10
                    else
                        clock <= clock - 8'd1;
                end
                YELLOW: begin
                    if (clock == 8'd1) begin
                        yellow <= 1'b0;
                        red    <= 1'b1;
                        clock  <= 8'd10;
                        st     <= RED;
                    end
                    else
                        clock <= clock - 8'd1;
                end
                default: st <= INIT;
            endcase
        end
    end
endmodule
