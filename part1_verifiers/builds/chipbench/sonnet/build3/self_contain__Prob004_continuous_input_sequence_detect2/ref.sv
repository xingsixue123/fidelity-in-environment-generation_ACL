module RefModule (
    input  wire clk,
    input  wire rst_n,
    input  wire data,
    input  wire data_valid,
    output wire match
);
    // Moore detector for 0110 over the valid bits only; ACC is a dedicated accept state (match high for one cycle).
    localparam [2:0] IDLE = 0, S0 = 1, S01 = 2, S011 = 3, ACC = 4;
    reg [2:0] state, next;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) state <= IDLE;
        else        state <= next;
    end

    always @(*) begin
        next = state;
        case (state)
            IDLE: if (data_valid && !data) next = S0;
            S0:   if (data_valid) next = data ? S01  : S0;
            S01:  if (data_valid) next = data ? S011 : S0;
            S011: if (data_valid) next = data ? IDLE : ACC;
            ACC:  if (!data_valid)  next = IDLE;           // restart from scratch
                  else              next = data ? IDLE : S0;
            default: next = IDLE;
        endcase
    end

    assign match = rst_n && (state == ACC);
endmodule
