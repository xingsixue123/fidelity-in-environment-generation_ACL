// Reference: Moore FSM for "0110" on valid data. Dedicated accept state ACC; match = (state == ACC), 0 while rst_n low.
// Invalid cycles (data_valid=0) are ignored (state held), except in ACC where detection restarts from scratch.
// Detections do not overlap (the last 0 of a detected sequence is not reused), but in the ACC cycle a valid 0 is taken
// as the first bit of the next sequence.
module RefModule (
    input  clk,
    input  rst_n,
    input  data,
    input  data_valid,
    output match
);
    localparam [2:0] IDLE = 0, S1 = 1, S2 = 2, S3 = 3, ACC = 4;
    reg [2:0] st;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) st <= IDLE;
        else case (st)
            IDLE: if (data_valid) st <= data ? IDLE : S1;   // 0
            S1:   if (data_valid) st <= data ? S2 : S1;     // 01
            S2:   if (data_valid) st <= data ? S3 : S1;     // 011
            S3:   if (data_valid) st <= data ? IDLE : ACC;  // 0110
            ACC:  st <= (data_valid && !data) ? S1 : IDLE;
            default: st <= IDLE;
        endcase
    end

    assign match = rst_n & (st == ACC);
endmodule
