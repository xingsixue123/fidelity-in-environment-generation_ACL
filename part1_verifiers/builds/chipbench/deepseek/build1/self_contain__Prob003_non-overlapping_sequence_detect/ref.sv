module RefModule(
    input  clk,
    input  rst_n,
    input  data,
    output reg match,
    output reg not_match
);
    localparam [2:0] S0=3'd0, S1=3'd1, S2=3'd2, S3=3'd3, S4=3'd4, S5=3'd5, SD=3'd6;
    localparam [5:0] TARGET = 6'b011100;
    reg [2:0] state;
    reg [5:0] sr;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state <= S0;
            sr <= 6'b0;
        end else begin
            case (state)
                S0: begin sr <= {sr[4:0], data}; state <= S1; end
                S1: begin sr <= {sr[4:0], data}; state <= S2; end
                S2: begin sr <= {sr[4:0], data}; state <= S3; end
                S3: begin sr <= {sr[4:0], data}; state <= S4; end
                S4: begin sr <= {sr[4:0], data}; state <= S5; end
                S5: begin sr <= {sr[4:0], data}; state <= SD; end
                SD: begin sr <= {5'b0, data}; state <= S1; end
                default: begin state <= S0; sr <= 6'b0; end
            endcase
        end
    end
    always @(*) begin
        match = (state==SD) && (sr==TARGET);
        not_match = (state==SD) && (sr!=TARGET);
        if (!rst_n) begin match=1'b0; not_match=1'b0; end
    end
endmodule
