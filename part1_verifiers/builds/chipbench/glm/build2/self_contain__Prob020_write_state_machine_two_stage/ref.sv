module RefModule(
    input clk, rst, data, output logic flag
);
    logic [2:0] state, next;
    always_comb begin
        case(state)
            0: next=data?1:0;
            1: next=data?2:1;
            2: next=data?3:2;
            3: next=data?4:3;
            default: next=data?1:0;
        endcase
    end
    always_ff @(posedge clk or negedge rst) begin
        if(!rst) begin state<=0; flag<=0; end
        else begin state<=next; flag<=(next==4); end
    end
endmodule
