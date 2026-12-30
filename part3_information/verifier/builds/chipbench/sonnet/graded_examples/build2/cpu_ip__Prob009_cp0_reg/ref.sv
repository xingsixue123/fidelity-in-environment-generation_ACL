// Reference: MIPS-like CP0 register file (OpenMIPS style). Synchronous active-high reset.
// Per clock edge (rst = 0):
//   count++ (unless written), cause[15:10] <= int_i, timer_int set when compare != 0 && count == compare (old values),
//   register writes (we_i/waddr_i), then exception handling (later in priority, so it overrides a write to the bits it touches).
// data_o is combinational: 0 while rst = 1, else the register selected by raddr_i (0 for unmapped addresses).
module RefModule (
    input         clk,
    input         rst,
    input         we_i,
    input  [4:0]  waddr_i,
    input  [4:0]  raddr_i,
    input  [31:0] data_i,
    input  [31:0] excepttype_i,
    input  [5:0]  int_i,
    input  [31:0] current_inst_addr_i,
    input         is_in_delayslot_i,
    output     [31:0] data_o,
    output reg [31:0] count_o,
    output reg [31:0] compare_o,
    output reg [31:0] status_o,
    output reg [31:0] cause_o,
    output reg [31:0] epc_o,
    output reg [31:0] config_o,
    output reg [31:0] prid_o,
    output reg        timer_int_o
);
    localparam [4:0] R_COUNT = 5'd9, R_COMPARE = 5'd11, R_STATUS = 5'd12, R_CAUSE = 5'd13,
                     R_EPC = 5'd14, R_PRID = 5'd15, R_CONFIG = 5'd16;

    // exception program counter / BD update used by 0x1, 0x8, 0xa, 0xc, 0xd
    wire [31:0] epc_new = is_in_delayslot_i ? (current_inst_addr_i - 32'd4) : current_inst_addr_i;
    wire        exl     = status_o[1];

    always @(posedge clk) begin
        if (rst) begin
            count_o     <= 32'd0;
            compare_o   <= 32'd0;
            status_o    <= 32'h10000000;
            cause_o     <= 32'd0;
            epc_o       <= 32'd0;
            config_o    <= 32'h00008000;
            prid_o      <= 32'h004C0102;
            timer_int_o <= 1'b0;
        end else begin
            count_o        <= count_o + 32'd1;
            cause_o[15:10] <= int_i;

            if (compare_o != 32'd0 && count_o == compare_o)
                timer_int_o <= 1'b1;

            if (we_i) begin
                case (waddr_i)
                    R_COUNT:   count_o <= data_i;
                    R_COMPARE: begin compare_o <= data_i; timer_int_o <= 1'b0; end
                    R_STATUS:  status_o <= data_i;
                    R_EPC:     epc_o <= data_i;
                    R_CAUSE:   begin
                        cause_o[9:8]   <= data_i[9:8];
                        cause_o[23:22] <= data_i[23:22];
                    end
                    default: ;
                endcase
            end

            case (excepttype_i)
                32'h00000001: begin   // interrupt: epc/BD updated regardless of EXL
                    epc_o          <= epc_new;
                    cause_o[31]    <= is_in_delayslot_i;
                    status_o[1]    <= 1'b1;
                    cause_o[6:2]   <= 5'd0;
                end
                32'h00000008, 32'h0000000a, 32'h0000000c, 32'h0000000d: begin
                    if (!exl) begin
                        epc_o       <= epc_new;
                        cause_o[31] <= is_in_delayslot_i;
                    end
                    status_o[1] <= 1'b1;
                    case (excepttype_i[3:0])
                        4'h8: cause_o[6:2] <= 5'd8;
                        4'ha: cause_o[6:2] <= 5'd10;
                        4'hc: cause_o[6:2] <= 5'd12;
                        default: cause_o[6:2] <= 5'd13;
                    endcase
                end
                32'h0000000e: status_o[1] <= 1'b0;   // ERET
                default: ;
            endcase
        end
    end

    assign data_o = rst                  ? 32'd0     :
                    (raddr_i == R_COUNT)   ? count_o   :
                    (raddr_i == R_COMPARE) ? compare_o :
                    (raddr_i == R_STATUS)  ? status_o  :
                    (raddr_i == R_CAUSE)   ? cause_o   :
                    (raddr_i == R_EPC)     ? epc_o     :
                    (raddr_i == R_PRID)    ? prid_o    :
                    (raddr_i == R_CONFIG)  ? config_o  : 32'd0;
endmodule
