module RefModule (
    input            clk,
    input            rst_n,
    input            pass_request,
    output reg [7:0] clock,
    output reg       red,
    output reg       yellow,
    output reg       green
);
    // After reset release: two edges with lights off (clock 9, 8), third edge
    // red on with clock 10.  Red 10..1, green 60..1, yellow 5..1; the light
    // changes on the edge where the countdown would leave 1, together with the
    // reload.  During green, pass_request with clock > 10 sets clock to 10.
    localparam IA = 3'd0, IB = 3'd1, IC = 3'd2, RED = 3'd3, GRN = 3'd4, YEL = 3'd5;
    reg [2:0] st;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            st <= IA; clock <= 8'd10; red <= 1'b0; yellow <= 1'b0; green <= 1'b0;
        end else begin
            case (st)
                IA: begin clock <= clock - 8'd1; st <= IB; end
                IB: begin clock <= clock - 8'd1; st <= IC; end
                IC: begin clock <= 8'd10; red <= 1'b1; st <= RED; end
                RED: begin
                    if (clock == 8'd1) begin clock <= 8'd60; red <= 1'b0; green <= 1'b1; st <= GRN; end
                    else clock <= clock - 8'd1;
                end
                GRN: begin
                    if (clock == 8'd1) begin clock <= 8'd5; green <= 1'b0; yellow <= 1'b1; st <= YEL; end
                    else if (pass_request && clock > 8'd10) clock <= 8'd10;
                    else clock <= clock - 8'd1;
                end
                YEL: begin
                    if (clock == 8'd1) begin clock <= 8'd10; yellow <= 1'b0; red <= 1'b1; st <= RED; end
                    else clock <= clock - 8'd1;
                end
                default: st <= IA;
            endcase
        end
    end
endmodule
