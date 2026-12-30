module RefModule(input clk, rst_n, data, output reg match, not_match);
    typedef enum logic [2:0] {G0,G1,G2,G3,G4,G5,BAD} state_t;
    state_t state;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= G0; match <= 0; not_match <= 0;
        end else begin
            match <= 0; not_match <= 0;
            case (state)
                G0: state <= data ? G1 : BAD;
                G1: state <= data ? G2 : G2;
                G2: state <= data ? G3 : G3;
                G3: state <= data ? G4 : G4;
                G4: state <= data ? G5 : G5;
                G5: begin if (data) match <= 1; else not_match <= 1; state <= G0; end
                default: begin not_match <= 1; state <= G0; end
            endcase
        end
    end
endmodule
