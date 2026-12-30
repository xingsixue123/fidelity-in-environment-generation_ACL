`default_nettype wire
module RefModule (
    input            clk,
    input            rst_n,
    input      [1:0] wave_choice,
    output reg [4:0] wave
);
    reg [4:0] cnt;        // square-wave phase counter (cleared while another wave is selected)
    reg       dir_up;     // triangle direction (down when the triangle is (re)selected)

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wave   <= 5'd0;
            cnt    <= 5'd0;
            dir_up <= 1'b0;
        end else begin
            case (wave_choice)
                2'd0: begin   // square
                    dir_up <= 1'b0;
                    cnt    <= (cnt == 5'd19) ? 5'd0 : cnt + 5'd1;
                    if (cnt == 5'd9)       wave <= 5'd20;
                    else if (cnt == 5'd19) wave <= 5'd0;
                end
                2'd1: begin   // sawtooth
                    dir_up <= 1'b0;
                    cnt    <= 5'd0;
                    wave   <= (wave >= 5'd20) ? 5'd0 : wave + 5'd1;
                end
                2'd2: begin   // triangle
                    cnt <= 5'd0;
                    if (!dir_up) begin
                        if (wave == 5'd0) begin wave <= 5'd1; dir_up <= 1'b1; end
                        else                    wave <= wave - 5'd1;
                    end else begin
                        if (wave >= 5'd20) begin wave <= 5'd19; dir_up <= 1'b0; end
                        else                     wave <= wave + 5'd1;
                    end
                end
                default: begin   // never applied
                    cnt <= 5'd0;
                    wave <= 5'bx;
                end
            endcase
        end
    end
endmodule
