module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       pass_request,
    output reg  [7:0] clock,
    output reg        red,
    output reg        yellow,
    output reg        green
);
    // reset: lights off, clock=10; edges after release: clock 9, 8, then red with clock 10.
    // red 10..1, green 60..1 (pass_request while green and clock>10 -> clock 10), yellow 5..1.
    localparam [2:0] S_I0 = 3'd0, S_I1 = 3'd1, S_I2 = 3'd2, S_RED = 3'd3, S_GRN = 3'd4, S_YEL = 3'd5;
    reg [2:0] st;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            st <= S_I0; clock <= 8'd10;
            red <= 1'b0; yellow <= 1'b0; green <= 1'b0;
        end else begin
            case (st)
                S_I0: begin clock <= clock - 8'd1; st <= S_I1; end
                S_I1: begin clock <= clock - 8'd1; st <= S_I2; end
                S_I2: begin clock <= 8'd10; red <= 1'b1; st <= S_RED; end
                S_RED: begin
                    if (clock == 8'd1) begin clock <= 8'd60; red <= 1'b0; green <= 1'b1; st <= S_GRN; end
                    else clock <= clock - 8'd1;
                end
                S_GRN: begin
                    if (clock == 8'd1) begin clock <= 8'd5; green <= 1'b0; yellow <= 1'b1; st <= S_YEL; end
                    else if (pass_request && clock > 8'd10) clock <= 8'd10;
                    else clock <= clock - 8'd1;
                end
                S_YEL: begin
                    if (clock == 8'd1) begin clock <= 8'd10; yellow <= 1'b0; red <= 1'b1; st <= S_RED; end
                    else clock <= clock - 8'd1;
                end
                default: st <= S_I0;
            endcase
        end
    end
endmodule
