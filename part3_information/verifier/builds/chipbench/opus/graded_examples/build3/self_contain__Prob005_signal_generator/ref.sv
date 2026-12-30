`default_nettype wire

module RefModule (
    input            clk,
    input            rst_n,
    input      [1:0] wave_choice,
    output     [4:0] wave
);
    reg [4:0] w;       // current waveform value
    reg [4:0] cnt;     // clocks since square wave was selected (mod 20)
    reg       up;      // triangle direction (cleared while triangle not selected -> count down first)
    reg       unk;     // wave_choice==3 (undefined by the spec) was seen -> output don't care until reset

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            w   <= 5'd0;
            cnt <= 5'd0;
            up  <= 1'b0;
            unk <= 1'b0;
        end else begin
            cnt <= 5'd0;
            up  <= 1'b0;
            case (wave_choice)
                2'd0: begin
                    cnt <= (cnt == 5'd19) ? 5'd0 : cnt + 5'd1;
                    if (cnt == 5'd9)       w <= 5'd20;
                    else if (cnt == 5'd19) w <= 5'd0;
                end
                2'd1: w <= (w == 5'd20) ? 5'd0 : w + 5'd1;
                2'd2: begin
                    if (up) begin
                        if (w == 5'd20) begin w <= 5'd19; up <= 1'b0; end
                        else begin w <= w + 5'd1; up <= 1'b1; end
                    end else begin
                        if (w == 5'd0) begin w <= 5'd1; up <= 1'b1; end
                        else begin w <= w - 5'd1; up <= 1'b0; end
                    end
                end
                default: unk <= 1'b1;
            endcase
        end
    end

    assign wave = unk ? 5'bx : w;
endmodule
