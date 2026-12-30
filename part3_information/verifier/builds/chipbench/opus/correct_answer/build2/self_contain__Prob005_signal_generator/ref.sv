module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [1:0] wave_choice,
    output reg  [4:0] wave
);
    // prev_sel  : wave_choice seen at the previous clock edge (3 after reset = "nothing selected yet")
    // hold      : square wave clocks spent at the current level
    // up        : triangle direction
    reg [1:0] prev_sel;
    reg [3:0] hold;
    reg       up;

    wire       newly   = (wave_choice != prev_sel);
    wire [3:0] hold_c  = newly ? 4'd0 : hold;
    wire       up_c    = newly ? (wave == 5'd0) : up;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wave     <= 5'd0;
            prev_sel <= 2'd3;
            hold     <= 4'd0;
            up       <= 1'b1;
        end else begin
            prev_sel <= wave_choice;
            case (wave_choice)
                2'd0: begin                         // square: 10 clocks per level
                    if (hold_c == 4'd9) begin
                        hold <= 4'd0;
                        wave <= (wave == 5'd20) ? 5'd0 : 5'd20;
                    end else begin
                        hold <= hold_c + 4'd1;
                    end
                end
                2'd1: begin                         // sawtooth 0..20, wrap to 0
                    wave <= (wave >= 5'd20) ? 5'd0 : wave + 5'd1;
                end
                2'd2: begin                         // triangle 0..20..0
                    if (up_c) begin
                        if (wave >= 5'd20) begin up <= 1'b0; wave <= 5'd19; end
                        else               begin up <= 1'b1; wave <= wave + 5'd1; end
                    end else begin
                        if (wave == 5'd0)  begin up <= 1'b1; wave <= 5'd1; end
                        else               begin up <= 1'b0; wave <= wave - 5'd1; end
                    end
                end
                default: ;
            endcase
        end
    end
endmodule
