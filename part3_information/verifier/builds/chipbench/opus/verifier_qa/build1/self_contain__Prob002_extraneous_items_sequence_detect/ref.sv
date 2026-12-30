// Reference: detect 011XXX110 (oldest bit first). a_tem shifts at every edge; the front and back
// halves are each checked into a register at the next edge and ANDed, so match is high after the
// second rising edge following the application of the pattern's last bit. Async active-low reset.
module RefModule (
    input  clk,
    input  rst_n,
    input  a,
    output match
);
    reg [8:0] a_tem;
    reg       match_f, match_b;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) a_tem <= 9'b0;
        else        a_tem <= {a_tem[7:0], a};
    end
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            match_f <= 1'b0;
            match_b <= 1'b0;
        end else begin
            match_f <= (a_tem[8:6] == 3'b011);
            match_b <= (a_tem[2:0] == 3'b110);
        end
    end
    assign match = match_f & match_b;
endmodule
