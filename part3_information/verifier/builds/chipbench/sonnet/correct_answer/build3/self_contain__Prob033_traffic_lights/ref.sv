// Reference model: traffic light controller with pedestrian request.
// Visible behaviour: while rst_n is low everything is off and clock = 10.  After release the first two edges only
// count down (clock 9, 8) with all lights off; the third edge turns red on with clock = 10.  Red lasts 10 edges
// (clock 10..1), green 60 (60..1), yellow 5 (5..1); every light change happens on the edge that reloads the counter.
// pass_request during green with remaining time (clock) > 10 forces the counter to 10.
module RefModule (
    input            clk,
    input            rst_n,
    input            pass_request,
    output reg [7:0] clock,
    output reg       red,
    output reg       yellow,
    output reg       green
);
    localparam [2:0] W0 = 3'd0, W1 = 3'd1, W2 = 3'd2, S_RED = 3'd3, S_GRN = 3'd4, S_YEL = 3'd5;
    reg [2:0] phase;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            phase  <= W0;
            clock  <= 8'd10;
            red    <= 1'b0;
            yellow <= 1'b0;
            green  <= 1'b0;
        end else begin
            case (phase)
                W0: begin phase <= W1; clock <= clock - 8'd1; end
                W1: begin phase <= W2; clock <= clock - 8'd1; end
                W2: begin phase <= S_RED; clock <= 8'd10; red <= 1'b1; end
                S_RED: begin
                    if (clock == 8'd1) begin
                        phase <= S_GRN; clock <= 8'd60; red <= 1'b0; green <= 1'b1;
                    end else
                        clock <= clock - 8'd1;
                end
                S_GRN: begin
                    if (clock == 8'd1) begin
                        phase <= S_YEL; clock <= 8'd5; green <= 1'b0; yellow <= 1'b1;
                    end else if (pass_request && (clock > 8'd10))
                        clock <= 8'd10;
                    else
                        clock <= clock - 8'd1;
                end
                S_YEL: begin
                    if (clock == 8'd1) begin
                        phase <= S_RED; clock <= 8'd10; yellow <= 1'b0; red <= 1'b1;
                    end else
                        clock <= clock - 8'd1;
                end
                default: phase <= W0;
            endcase
        end
    end
endmodule
