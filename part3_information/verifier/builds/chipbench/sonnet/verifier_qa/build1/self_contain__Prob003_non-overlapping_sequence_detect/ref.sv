// Reference: Moore FSM processing the input in back-to-back groups of 6 bits (target 011100).
// match / not_match are decoded from the state only (high for one cycle after the 6th bit of a group), 0 while rst_n is low.
module RefModule (
    input      clk,
    input      rst_n,
    input      data,
    output reg match,
    output reg not_match
);
    localparam [3:0] S0 = 0,
                     G1 = 1, G2 = 2, G3 = 3, G4 = 4, G5 = 5,          // bits so far match 011100 (n bits consumed)
                     B1 = 6, B2 = 7, B3 = 8, B4 = 9, B5 = 10,         // group already diverged (n bits consumed)
                     MATCH = 11, NMATCH = 12;
    reg [3:0] st;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) st <= S0;
        else case (st)
            S0, MATCH, NMATCH: st <= data ? B1 : G1;   // first bit of a group must be 0
            G1: st <= data ? G2 : B2;                  // second bit must be 1
            G2: st <= data ? G3 : B3;                  // third bit must be 1
            G3: st <= data ? G4 : B4;                  // fourth bit must be 1
            G4: st <= data ? B5 : G5;                  // fifth bit must be 0
            G5: st <= data ? NMATCH : MATCH;           // sixth bit must be 0
            B1: st <= B2;
            B2: st <= B3;
            B3: st <= B4;
            B4: st <= B5;
            B5: st <= NMATCH;
            default: st <= S0;
        endcase
    end

    always @(*) begin
        match     = 1'b0;
        not_match = 1'b0;
        if (rst_n) begin
            if (st == MATCH)  match     = 1'b1;
            if (st == NMATCH) not_match = 1'b1;
        end
    end
endmodule
