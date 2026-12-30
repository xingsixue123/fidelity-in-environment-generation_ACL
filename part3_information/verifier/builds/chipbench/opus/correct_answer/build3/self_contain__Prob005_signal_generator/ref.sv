// Reference model: square / sawtooth / triangle generator (values 0..20).
//  - selecting a waveform (wave_choice differs from the value at the previous edge; at reset release the
//    previous value counts as 0) does not restart wave;
//  - square: toggles between 20 and 0 every 10 edges; on selection (and at reset release) the current value is
//    kept until the 10th edge, then 20, ... (selecting the square while wave = 20 is ambiguous and not tested);
//  - sawtooth: +1 per edge, 20 wraps to 0;
//  - triangle: one step per edge between 0 and 20; on selection it first counts down (up if wave = 0).
// wave_choice = 3 is unspecified (wave held here; not tested). Asynchronous active-low reset: wave = 0.
module RefModule (
    input            clk,
    input            rst_n,
    input      [1:0] wave_choice,
    output reg [4:0] wave
);
    reg [3:0] cnt;
    reg       up;
    reg [1:0] last;
    wire       sel_new = (wave_choice != last);
    wire [3:0] c       = sel_new ? 4'd0 : cnt;
    wire       dir_up  = sel_new ? (wave == 5'd0) : up;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wave <= 5'd0; cnt <= 4'd0; up <= 1'b1; last <= 2'd0;
        end else begin
            last <= wave_choice;
            cnt  <= (c == 4'd9) ? 4'd0 : c + 4'd1;
            case (wave_choice)
                2'd0: if (c == 4'd9) wave <= (wave == 5'd20) ? 5'd0 : 5'd20;
                2'd1: wave <= (wave >= 5'd20) ? 5'd0 : wave + 5'd1;
                2'd2: begin
                    if (dir_up) begin
                        if (wave >= 5'd20) begin wave <= 5'd19; up <= 1'b0; end
                        else begin wave <= wave + 5'd1; up <= 1'b1; end
                    end else begin
                        if (wave == 5'd0) begin wave <= 5'd1; up <= 1'b1; end
                        else begin wave <= wave - 5'd1; up <= 1'b0; end
                    end
                end
                default: ;
            endcase
        end
    end
endmodule
