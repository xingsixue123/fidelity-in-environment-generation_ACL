module RefModule (
    input  clk,
    input  rst_n,
    input  data,
    input  data_valid,
    output match
);
    // Moore detector for 0110 over the valid bits only (non-overlapping).
    //  IDLE: nothing useful seen, S1: "0", S2: "01", S3: "011", ACC: "0110" just completed (match = 1)
    // data_valid = 0 holds the state, except in ACC where detection restarts from scratch.
    // In ACC a valid 0 is taken as the first bit of the next 0110; a valid 1 goes back to IDLE.
    localparam [2:0] IDLE = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, ACC = 3'd4;
    reg [2:0] st;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) st <= IDLE;
        else case (st)
            IDLE: if (data_valid) st <= data ? IDLE : S1;
            S1:   if (data_valid) st <= data ? S2   : S1;
            S2:   if (data_valid) st <= data ? S3   : S1;
            S3:   if (data_valid) st <= data ? IDLE : ACC;
            ACC:  st <= (data_valid && !data) ? S1 : IDLE;
            default: st <= IDLE;
        endcase
    end

    assign match = rst_n & (st == ACC);
endmodule
