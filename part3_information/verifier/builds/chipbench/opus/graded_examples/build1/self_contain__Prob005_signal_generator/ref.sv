module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [1:0] wave_choice,
    output reg  [4:0] wave
);
    reg [4:0] cnt;   // square-wave clock counter; cleared whenever square is not selected
    reg       up;    // triangle direction; cleared (= count down) whenever triangle is not selected

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wave <= 5'd0;
            cnt  <= 5'd0;
            up   <= 1'b0;
        end else begin
            cnt <= (wave_choice != 2'd0) ? 5'd0 :
                   (cnt == 5'd19)        ? 5'd0 : cnt + 5'd1;
            if (wave_choice != 2'd2) up <= 1'b0;
            case (wave_choice)
                2'd0: begin // square: keep current value 10 clocks, then 20 x10, 0 x10, ...
                    if (cnt == 5'd9)       wave <= 5'd20;
                    else if (cnt == 5'd19) wave <= 5'd0;
                end
                2'd1: begin // sawtooth: +1 per clock, 20 wraps to 0
                    wave <= (wave == 5'd20) ? 5'd0 : wave + 5'd1;
                end
                2'd2: begin // triangle: first down from the current value (up if at 0), bounce at 0/20
                    if (wave == 5'd0) begin
                        wave <= 5'd1;
                        up   <= 1'b1;
                    end else if (wave == 5'd20) begin
                        wave <= 5'd19;
                        up   <= 1'b0;
                    end else begin
                        wave <= up ? wave + 5'd1 : wave - 5'd1;
                    end
                end
                default: ;  // wave_choice = 3 unspecified (never driven by the testbench)
            endcase
        end
    end
endmodule
