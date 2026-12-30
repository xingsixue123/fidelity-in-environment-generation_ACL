module TopModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [1:0] wave_choice,
    output reg  [4:0] wave
);
    reg [3:0] cnt;      // clock counter for the square wave half-period
    reg       dir_up;   // triangle direction: 1 = rising
    reg [1:0] last;     // previous wave_choice, to detect a change of selection

    wire       chg      = (wave_choice != last);
    wire [3:0] cnt_now  = chg ? 4'd0 : cnt;
    wire       dir_now  = chg ? (wave == 5'd0) : dir_up;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wave   <= 5'd0;
            cnt    <= 4'd0;
            dir_up <= 1'b1;
            last   <= 2'd0;
        end else begin
            last <= wave_choice;
            cnt  <= (cnt_now == 4'd9) ? 4'd0 : cnt_now + 4'd1;

            case (wave_choice)
                2'd0: begin // square: hold 10 clocks, then toggle between 20 and 0
                    if (cnt_now == 4'd9)
                        wave <= (wave == 5'd20) ? 5'd0 : 5'd20;
                end
                2'd1: begin // sawtooth 0..20 then wrap
                    wave <= (wave == 5'd20) ? 5'd0 : wave + 5'd1;
                end
                2'd2: begin // triangle 0..20..0
                    if (dir_now) begin
                        if (wave == 5'd20) begin
                            wave   <= 5'd19;
                            dir_up <= 1'b0;
                        end else begin
                            wave   <= wave + 5'd1;
                            dir_up <= 1'b1;
                        end
                    end else begin
                        if (wave == 5'd0) begin
                            wave   <= 5'd1;
                            dir_up <= 1'b1;
                        end else begin
                            wave   <= wave - 5'd1;
                            dir_up <= 1'b0;
                        end
                    end
                end
                default: wave <= wave;
            endcase
        end
    end
endmodule
