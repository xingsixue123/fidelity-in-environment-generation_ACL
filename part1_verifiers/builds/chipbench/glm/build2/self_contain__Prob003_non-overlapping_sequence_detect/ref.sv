module RefModule(
    input clk, rst_n, data, output logic match, not_match
);
    logic [2:0] state, next;
    logic [5:0] group, next_group;
    always_comb begin
        case (state)
            0,1,2,3,4: next = state + 1;
            5: next = (next_group == 6'b011100) ? 6 : 7;
            default: next = 0;
        endcase
        next_group = {group[4:0], data};
    end
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin state <= 0; group <= 0; end
        else begin state <= next; group <= next_group; end
    end
    assign match = (state==6);
    assign not_match = (state==7);
endmodule
