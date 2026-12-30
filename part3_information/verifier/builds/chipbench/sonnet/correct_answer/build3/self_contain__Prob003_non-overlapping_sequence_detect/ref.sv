// Reference model: non-overlapping 6-bit group detector for 011100 (Moore outputs)
module RefModule (
    input  clk,
    input  rst_n,
    input  data,
    output reg match,
    output reg not_match
);
    localparam [5:0] TARGET = 6'b011100;

    reg [2:0] pos;    // index (0..5) of the group bit that the next clock edge consumes
    reg       bad;    // a mismatch has been seen in the group being collected / just completed
    reg       fin;    // 1: the previous edge completed a group, 'bad' holds its verdict

    // view of the state as seen by the next edge (after a finished group a new one starts)
    wire [2:0] p_eff   = fin ? 3'd0 : pos;
    wire       bad_eff = fin ? 1'b0 : bad;
    wire       exp_bit = TARGET[3'd5 - p_eff];
    wire       bad_nxt = bad_eff | (data !== exp_bit);

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            pos <= 3'd0;
            bad <= 1'b0;
            fin <= 1'b0;
        end else begin
            bad <= bad_nxt;
            if (p_eff == 3'd5) begin
                pos <= 3'd0;
                fin <= 1'b1;
            end else begin
                pos <= p_eff + 3'd1;
                fin <= 1'b0;
            end
        end
    end

    // Moore outputs: functions of the registered state only (0 while rst_n is low)
    always @(*) begin
        match     = 1'b0;
        not_match = 1'b0;
        if (rst_n && fin) begin
            match     = ~bad;
            not_match = bad;
        end
    end
endmodule
