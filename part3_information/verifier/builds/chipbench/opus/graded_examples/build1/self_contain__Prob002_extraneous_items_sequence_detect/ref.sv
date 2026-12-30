module RefModule (
    input  wire clk,
    input  wire rst_n,
    input  wire a,
    output wire match
);
    reg [8:0] a_tem;
    reg       match_f;   // registered front-half check  (a_tem[8:6] == 3'b011)
    reg       match_b;   // registered back-half check   (a_tem[2:0] == 3'b110)

    // Asynchronous active-low reset; a shifts into the LSB; both half checks are
    // registered once and ANDed -> match rises on the 2nd rising edge after the
    // last pattern bit is applied.
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            a_tem   <= 9'b0;
            match_f <= 1'b0;
            match_b <= 1'b0;
        end else begin
            a_tem   <= {a_tem[7:0], a};
            match_f <= (a_tem[8:6] == 3'b011);
            match_b <= (a_tem[2:0] == 3'b110);
        end
    end

    assign match = match_f & match_b;
endmodule
