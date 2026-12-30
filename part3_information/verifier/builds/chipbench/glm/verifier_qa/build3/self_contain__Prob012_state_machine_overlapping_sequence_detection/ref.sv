module RefModule(input clk, rst, data, output reg flag);
    logic [2:0] state, next;
    localparam S0=3'd0,S1=3'd1,S2=3'd2,S3=3'd3,S4=3'd4,W1=3'd5;
    always_comb begin
        case (state)
            S0: next = data ? S1 : S0;
            S1: next = data ? S2 : S0;
            S2: next = data ? S3 : S1;
            S3: next = data ? S4 : S2;
            S4: next = W1;
            W1: next = data ? S1 : S0;
        endcase
    end
    always_ff @(posedge clk or negedge rst) begin
        if (!rst) begin state <= S0; flag <= 0; end
        else begin state <= next; flag <= (state==S4); end
    end
endmodule
