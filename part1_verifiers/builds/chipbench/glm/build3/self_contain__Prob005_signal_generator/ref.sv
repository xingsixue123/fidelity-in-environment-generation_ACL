module RefModule (
    input wire clk,
    input logic rst_n,
    input logic [1:0] wave_choice,
    output logic [4:0] wave
);
    logic [4:0] square_count;
    logic square_active;
    logic tri_dir;
    logic [4:0] wave_r;
    assign wave = wave_r;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            square_count <= 0;
            square_active <= 0;
            wave_r <= 0;
            tri_dir <= 0;
        end else begin
            case (wave_choice)
                2'd0: begin
                    if (!square_active) square_count <= 0;
                    else if (square_count == 10) begin square_count <= 0; wave_r <= (wave_r == 20) ? 0 : 20; end
                    else square_count <= square_count + 1;
                end
                2'd1: begin wave_r <= (wave_r == 20) ? 0 : wave_r + 1; end
                2'd2: begin
                    if (tri_dir == 0) begin wave_r <= wave_r + 1; if (wave_r >= 19) tri_dir <= 1; end
                    else begin wave_r <= wave_r - 1; if (wave_r <= 1) tri_dir <= 0; end
                end
            endcase
            square_active <= (wave_choice == 2'd0);
        end
    end
endmodule

