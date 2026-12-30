// Reference model: "0110" detector on the data_valid-qualified stream, Moore output from a dedicated accept state.
module RefModule (
    input  clk,
    input  rst_n,
    input  data,
    input  data_valid,
    output match
);
    localparam [2:0] IDLE = 3'd0,   // no useful prefix
                     GOT0 = 3'd1,   // "0"
                     GOT01 = 3'd2,  // "01"
                     GOT011 = 3'd3, // "011"
                     ACC  = 3'd4;   // "0110" accepted (match high in this state)

    reg [2:0] state;
    reg [2:0] nxt;

    always @(*) begin
        nxt = state;
        case (state)
            IDLE:   if (data_valid) nxt = data ? IDLE   : GOT0;
            GOT0:   if (data_valid) nxt = data ? GOT01  : GOT0;
            GOT01:  if (data_valid) nxt = data ? GOT011 : GOT0;
            GOT011: if (data_valid) nxt = data ? IDLE   : ACC;
            // accept state lasts one cycle; the next cycle starts from scratch (no overlap, no reuse of the last 0)
            ACC:    nxt = data_valid ? (data ? IDLE : GOT0) : IDLE;
            default: nxt = IDLE;
        endcase
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) state <= IDLE;
        else        state <= nxt;
    end

    assign match = rst_n & (state == ACC);
endmodule
